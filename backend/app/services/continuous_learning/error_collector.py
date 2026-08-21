"""错误案例采集服务：在对话、代码沙箱、测验中自动拦截错误事件并入库。

错误来源三类：
1. 代码沙箱运行报错（sandbox）
2. 测验选择题答错（quiz）
3. AI 对话中学生明确表示"不懂"（dialogue）
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.error_pattern import ErrorPattern

logger = logging.getLogger(__name__)


class ErrorCollectorService:
    """错误案例自动采集与入库服务。

    设计原则：
        - 采集失败不阻断主流程（沙箱执行、对话、测验），仅记录日志
        - 相同知识点+错误描述的重复错误会累加 frequency 而非重复入库
        - 支持批量采集和单条采集两种模式
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def collect_sandbox_error(
        self,
        *,
        user_id: uuid.UUID | None,
        course_id: uuid.UUID | None,
        knowledge_point: str,
        error_message: str,
        code_snippet: str | None = None,
        correct_hint: str | None = None,
        cohort: str | None = None,
    ) -> ErrorPattern | None:
        """采集代码沙箱运行报错事件。

        参数:
            user_id: 触发错误的用户ID
            course_id: 当前课程ID
            knowledge_point: 所属知识点名称
            error_message: 运行时错误信息
            code_snippet: 出错的代码片段
            correct_hint: 正确写法提示
            cohort: 届次标识

        返回值:
            创建或更新的错误案例对象；采集失败时返回 None
        """
        return self._upsert_error(
            knowledge_point=knowledge_point,
            error_description=error_message[:2000],
            wrong_answer=code_snippet,
            correct_answer=correct_hint,
            error_type="syntax",
            source="sandbox",
            user_id=user_id,
            course_id=course_id,
            cohort=cohort,
            meta_json={"code_snippet": code_snippet} if code_snippet else {},
        )

    def collect_quiz_error(
        self,
        *,
        user_id: uuid.UUID | None,
        course_id: uuid.UUID | None,
        knowledge_point: str,
        question_text: str,
        wrong_option: str,
        correct_option: str,
        cohort: str | None = None,
    ) -> ErrorPattern | None:
        """采集测验选择题答错事件。

        参数:
            user_id: 答题用户ID
            course_id: 课程ID
            knowledge_point: 题目所属知识点
            question_text: 题目文本
            wrong_option: 学生选择的错误选项
            correct_option: 正确选项
            cohort: 届次标识
        """
        return self._upsert_error(
            knowledge_point=knowledge_point,
            error_description=f"测验答错：{question_text[:500]}",
            wrong_answer=wrong_option,
            correct_answer=correct_option,
            error_type="conceptual",
            source="quiz",
            user_id=user_id,
            course_id=course_id,
            cohort=cohort,
        )

    def collect_dialogue_confusion(
        self,
        *,
        user_id: uuid.UUID | None,
        course_id: uuid.UUID | None,
        knowledge_point: str,
        dialogue_context: str,
        cohort: str | None = None,
    ) -> ErrorPattern | None:
        """采集 AI 对话中学生表示不理解的事件。

        参数:
            user_id: 对话用户ID
            course_id: 课程ID
            knowledge_point: 对话涉及的知识点
            dialogue_context: 对话上下文片段
            cohort: 届次标识
        """
        return self._upsert_error(
            knowledge_point=knowledge_point,
            error_description=f"对话中表示不理解：{dialogue_context[:500]}",
            wrong_answer=None,
            correct_answer=None,
            error_type="conceptual",
            source="dialogue",
            user_id=user_id,
            course_id=course_id,
            cohort=cohort,
            meta_json={"dialogue_context": dialogue_context[:1000]},
        )

    def search_historical_errors(
        self,
        *,
        course_title: str | None = None,
        knowledge_point: str | None = None,
        limit: int = 3,
    ) -> list[ErrorPattern]:
        """检索与课程/知识点相关的历史易错点，用于智能备课增强。

        按 frequency 降序返回最常出现的错误模式。

        参数:
            course_title: 课程名称（模糊匹配知识点）
            knowledge_point: 精确匹配知识点名称
            limit: 返回数量上限，默认3条

        返回值:
            按频次降序的错误案例列表
        """
        try:
            query = select(ErrorPattern)
            if knowledge_point:
                query = query.where(ErrorPattern.knowledge_point == knowledge_point)
            elif course_title:
                query = query.where(
                    ErrorPattern.knowledge_point.ilike(f"%{course_title}%")
                )
            query = query.order_by(ErrorPattern.frequency.desc()).limit(limit)
            return list(self.db.execute(query).scalars().all())
        except Exception:
            logger.exception("检索历史易错点失败")
            return []

    def _upsert_error(
        self,
        *,
        knowledge_point: str,
        error_description: str,
        wrong_answer: str | None,
        correct_answer: str | None,
        error_type: str,
        source: str,
        user_id: uuid.UUID | None,
        course_id: uuid.UUID | None,
        cohort: str | None,
        meta_json: dict | None = None,
    ) -> ErrorPattern | None:
        """去重入库：相同知识点+相似错误描述的记录累加 frequency。

        失败时记录日志并返回 None，不抛出异常以保护主流程。
        """
        try:
            # 查找已有相似记录
            existing = self.db.execute(
                select(ErrorPattern).where(
                    ErrorPattern.knowledge_point == knowledge_point,
                    ErrorPattern.error_description == error_description[:2000],
                    ErrorPattern.source == source,
                )
            ).scalar_one_or_none()

            if existing is not None:
                existing.frequency += 1
                existing.updated_at = datetime.now(timezone.utc)
                self.db.commit()
                self.db.refresh(existing)
                logger.info("错误案例频次+1：id=%s freq=%d", existing.id, existing.frequency)
                return existing

            pattern = ErrorPattern(
                knowledge_point=knowledge_point,
                error_description=error_description[:2000],
                wrong_answer=wrong_answer,
                correct_answer=correct_answer,
                error_type=error_type,
                source=source,
                user_id=user_id,
                course_id=course_id,
                cohort=cohort,
                meta_json=meta_json or {},
            )
            self.db.add(pattern)
            self.db.commit()
            self.db.refresh(pattern)
            logger.info("新增错误案例：id=%s kp=%s source=%s", pattern.id, knowledge_point, source)
            return pattern
        except Exception:
            logger.exception("错误案例入库失败：kp=%s source=%s", knowledge_point, source)
            self.db.rollback()
            return None
