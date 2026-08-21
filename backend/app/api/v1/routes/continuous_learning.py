"""持续学习创新功能 API 路由：遗忘风险、AI 反馈、进化日志、画像趋势。"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_current_user
from app.models import User
from app.models.error_pattern import ErrorPattern
from app.models.ta_ai_feedback import TaAiFeedback
from app.schemas.continuous_learning import (
    AiFeedbackCreate,
    AiFeedbackDTO,
    ErrorPatternCreate,
    ErrorPatternDTO,
    EvolutionLogEntry,
    EvolutionLogResponse,
    ForgettingRiskResponse,
    ProfileTrendResponse,
    DimensionTrendItem,
)
from app.services.continuous_learning.error_collector import ErrorCollectorService
from app.services.continuous_learning.forgetting_curve import ForgettingRiskCalculator

logger = logging.getLogger(__name__)

router = APIRouter()


# ========== 辅助函数 ==========

def _user_internal_id(db: Session, external_id: str):
    """将登录态 external_id 转为内部 UUID。"""
    import uuid as _uuid
    try:
        return _uuid.UUID(str(external_id))
    except (ValueError, TypeError):
        pass
    user = db.execute(select(User).where(User.external_id == external_id)).scalar_one_or_none()
    return user.id if user else None


# ========== 遗忘风险 API ==========

@router.get("/forgetting-risks", response_model=ForgettingRiskResponse)
async def get_forgetting_risks(
    course_id: str | None = Query(default=None),
    limit: int = Query(default=5, ge=1, le=20),
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ForgettingRiskResponse:
    """获取当前用户的遗忘风险知识点列表。

    基于艾宾浩斯遗忘曲线计算各知识点的遗忘概率，按风险降序返回。
    前端学习行为仪表盘中的"需要复习的知识点"卡片使用此接口。
    """
    user_uuid = _user_internal_id(db, current_user.id)
    if user_uuid is None:
        return ForgettingRiskResponse(items=[], total=0)

    calculator = ForgettingRiskCalculator(db)
    items = calculator.get_forgetting_risks(
        user_id=user_uuid, course_id=course_id, limit=limit,
    )
    return ForgettingRiskResponse(items=items, total=len(items))


# ========== AI 反馈 API ==========

@router.post("/feedback/ai-output", response_model=AiFeedbackDTO)
async def submit_ai_feedback(
    payload: AiFeedbackCreate,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AiFeedbackDTO:
    """提交教师对 AI 输出的评分反馈（1-5 星 + 可选文字意见）。

    用于 RLHF 反馈收集，支撑系统持续优化。
    """
    user_uuid = _user_internal_id(db, current_user.id)
    if user_uuid is None:
        raise HTTPException(status_code=403, detail="用户不存在")

    feedback = TaAiFeedback(
        user_id=user_uuid,
        ai_output_id=payload.ai_output_id,
        ai_output_type=payload.ai_output_type,
        rating=payload.rating,
        comment=payload.comment,
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)

    logger.info(
        "AI 反馈已提交：user=%s type=%s rating=%d",
        current_user.id, payload.ai_output_type, payload.rating,
    )

    return AiFeedbackDTO(
        id=str(feedback.id),
        user_id=str(feedback.user_id),
        ai_output_id=feedback.ai_output_id,
        ai_output_type=feedback.ai_output_type,
        rating=feedback.rating,
        comment=feedback.comment,
        created_at=feedback.created_at.isoformat() if feedback.created_at else None,
    )


# ========== 画像演化趋势 API ==========

@router.get("/profile-trend", response_model=ProfileTrendResponse)
async def get_profile_trend(
    course_id: str | None = Query(default=None),
    weeks: int = Query(default=8, ge=1, le=52),
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileTrendResponse:
    """获取用户画像各维度的按周演化趋势数据。

    前端"能力演化曲线图"使用此接口，横轴为周、纵轴为维度得分变化。
    """
    from app.models.learning import CourseProfile, ProfileDimension, ProfileEvidence

    user_uuid = _user_internal_id(db, current_user.id)
    if user_uuid is None:
        return ProfileTrendResponse(user_id=current_user.id, trends={}, weekly_data=[])

    # 查询当前用户的画像关联的维度（通过 course_profiles 表过滤 user_id）
    dims = db.execute(
        select(ProfileDimension)
        .join(CourseProfile, ProfileDimension.profile_id == CourseProfile.id)
        .where(
            ProfileDimension.status == "active",
            CourseProfile.user_id == user_uuid,
        )
    ).scalars().all()

    # 按周聚合证据变化
    now = datetime.now(timezone.utc)
    weekly_data: list[DimensionTrendItem] = []
    latest_trends: dict[str, int] = {}

    for dim in dims:
        if course_id and dim.profile_id:
            # 检查该维度对应的课程画像是否匹配指定的课程
            dim_profile = db.get(CourseProfile, dim.profile_id)
            if dim_profile and str(dim_profile.course_id) != course_id:
                continue

        weekly_changes: list[dict] = []
        for week_idx in range(weeks):
            week_start = now - timedelta(weeks=week_idx + 1)
            week_end = now - timedelta(weeks=week_idx)

            # 查询该周内的证据 delta 总和（限定当前用户）
            evidence_delta = db.execute(
                select(func.coalesce(func.sum(ProfileEvidence.delta), 0)).where(
                    ProfileEvidence.dimension_key == dim.dimension_key,
                    ProfileEvidence.user_id == user_uuid,
                    ProfileEvidence.created_at >= week_start,
                    ProfileEvidence.created_at < week_end,
                )
            ).scalar()

            weekly_changes.append({
                "week": weeks - week_idx,
                "score": dim.score + evidence_delta,
                "delta": evidence_delta,
            })

        weekly_changes.reverse()

        # 最新周的变化值
        if weekly_changes:
            latest_delta = weekly_changes[-1]["delta"]
            latest_trends[dim.dimension_key] = latest_delta

        weekly_data.append(
            DimensionTrendItem(
                dimension_key=dim.dimension_key,
                dimension_name=dim.dimension_name,
                weekly_changes=weekly_changes,
            )
        )

    return ProfileTrendResponse(
        user_id=current_user.id,
        trends=latest_trends,
        weekly_data=weekly_data,
    )


# ========== 系统进化日志 API ==========

@router.get("/evolution-log", response_model=EvolutionLogResponse)
async def get_evolution_log(
    days: int = Query(default=7, ge=1, le=30),
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EvolutionLogResponse:
    """获取系统进化日志：本周新增的错误模式数量、反思器调整记录、反馈统计。

    只读接口，供"系统进化日志"展示页面使用。
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # 统计新增错误模式
    new_errors_count = db.execute(
        select(func.count(ErrorPattern.id)).where(ErrorPattern.created_at >= cutoff)
    ).scalar() or 0

    # 统计收到的反馈数量
    feedback_count = db.execute(
        select(func.count(TaAiFeedback.id)).where(TaAiFeedback.created_at >= cutoff)
    ).scalar() or 0

    # 按日聚合错误模式新增记录
    error_by_date: dict[str, int] = {}
    recent_errors = db.execute(
        select(ErrorPattern).where(ErrorPattern.created_at >= cutoff).order_by(ErrorPattern.created_at)
    ).scalars().all()
    for err in recent_errors:
        date_key = err.created_at.strftime("%Y-%m-%d") if err.created_at else "unknown"
        error_by_date[date_key] = error_by_date.get(date_key, 0) + 1

    # 按日聚合反馈记录
    feedback_by_date: dict[str, int] = {}
    recent_feedback = db.execute(
        select(TaAiFeedback).where(TaAiFeedback.created_at >= cutoff).order_by(TaAiFeedback.created_at)
    ).scalars().all()
    for fb in recent_feedback:
        date_key = fb.created_at.strftime("%Y-%m-%d") if fb.created_at else "unknown"
        feedback_by_date[date_key] = feedback_by_date.get(date_key, 0) + 1

    # 组装日志条目
    entries: list[EvolutionLogEntry] = []
    all_dates = sorted(set(list(error_by_date.keys()) + list(feedback_by_date.keys())))

    for date_key in all_dates:
        err_count = error_by_date.get(date_key, 0)
        fb_count = feedback_by_date.get(date_key, 0)

        if err_count > 0:
            entries.append(EvolutionLogEntry(
                date=date_key,
                event_type="error_pattern_added",
                description=f"系统新发现 {err_count} 个学生错误模式",
                count=err_count,
            ))
        if fb_count > 0:
            entries.append(EvolutionLogEntry(
                date=date_key,
                event_type="feedback_received",
                description=f"收到 {fb_count} 条教师对 AI 输出的评价反馈",
                count=fb_count,
            ))

    entries.sort(key=lambda e: e.date, reverse=True)

    return EvolutionLogResponse(
        entries=entries,
        summary={
            "new_error_patterns": new_errors_count,
            "reflector_adjustments": 0,  # 待反思器实际运行后填充
            "feedback_count": feedback_count,
            "analysis_period_days": days,
        },
    )


# ========== 错误案例手动录入 API（管理员/教师用） ==========

@router.post("/error-patterns", response_model=ErrorPatternDTO)
async def create_error_pattern(
    payload: ErrorPatternCreate,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ErrorPatternDTO:
    """手动录入错误案例（教师或管理员使用）。

    自动入库逻辑嵌入在沙箱/测验/对话服务中，该接口供人工补充。
    """
    collector = ErrorCollectorService(db)

    import uuid as _uuid
    user_uuid = _uuid.UUID(payload.user_id) if payload.user_id else None
    course_uuid = _uuid.UUID(payload.course_id) if payload.course_id else None

    pattern = collector._upsert_error(
        knowledge_point=payload.knowledge_point,
        error_description=payload.error_description,
        wrong_answer=payload.wrong_answer,
        correct_answer=payload.correct_answer,
        error_type=payload.error_type,
        source=payload.source,
        user_id=user_uuid,
        course_id=course_uuid,
        cohort=payload.cohort,
        meta_json=payload.meta_json,
    )

    if pattern is None:
        raise HTTPException(status_code=500, detail="错误案例入库失败")

    return ErrorPatternDTO(
        id=str(pattern.id),
        knowledge_point=pattern.knowledge_point,
        error_description=pattern.error_description,
        wrong_answer=pattern.wrong_answer,
        correct_answer=pattern.correct_answer,
        error_type=pattern.error_type,
        source=pattern.source,
        user_id=str(pattern.user_id) if pattern.user_id else None,
        course_id=str(pattern.course_id) if pattern.course_id else None,
        frequency=pattern.frequency,
        cohort=pattern.cohort,
        created_at=pattern.created_at.isoformat() if pattern.created_at else None,
    )
