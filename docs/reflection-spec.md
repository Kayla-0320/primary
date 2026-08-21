# 反思器模块接口规范

## 概述

反思器（Reflector）是持续学习闭环的核心组件之一，负责分析多智能体（Agent）在一定时间窗口内的表现偏差，并输出结构化的权重调整建议。

## 模块位置

- 服务实现：`backend/app/services/continuous_learning/reflector.py`
- 调用入口：编排引擎定期调用，或由管理员手动触发

## 输入接口

### 调用方式

```python
from app.services.continuous_learning.reflector import ReflectorService

reflector = ReflectorService(db)
result = reflector.analyze_agents(window_days=7, current_weights=current_weights)
```

### 参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `window_days` | `int` | 否 | 分析时间窗口（天），默认 7 天 |
| `current_weights` | `dict[str, float]` | 否 | 各 Agent 的当前调度权重，键为 Agent 名称 |

### 数据来源

反思器读取 `AgentTraceEvent` 表（Agent 调用日志），字段要求：

| 字段 | 类型 | 说明 |
|------|------|------|
| `agent_name` | `str` | Agent 名称标识 |
| `status` | `str` | 调用状态：success / completed / ok / done 表示成功 |
| `error` | `str \| None` | 错误信息（非空表示失败） |
| `created_at` | `datetime` | 调用时间 |

## 输出接口

### 分析结果 `ReflectorAnalysisResult`

```json
{
  "analysis_window_days": 7,
  "total_agents_analyzed": 5,
  "adjustments": [...],
  "healthy_agents": ["CodeSandboxAgent", "DiagramAgent"],
  "analyzed_at": "2026-08-21T10:00:00+00:00"
}
```

### 调整建议 `AgentAdjustmentSuggestion`

```json
{
  "agent_name": "TaLessonPlanAgent",
  "adjustment_type": "decrease_weight",
  "reason": "失败率 60.0% 超过阈值 50%；总调用 10 次",
  "current_weight": 1.0,
  "suggested_weight": 0.82,
  "new_weight": 0.82,
  "failure_count": 6,
  "total_calls": 10,
  "failure_rate": 0.6,
  "confidence": 0.5,
  "analyzed_at": "2026-08-21T10:00:00+00:00"
}
```

### adjustment_type 枚举

| 值 | 说明 |
|------|------|
| `decrease_weight` | 建议降低调度权重 |
| `increase_weight` | 建议提升调度权重（表现优异） |
| `flag_for_review` | 连续严重失败，建议人工介入审查 |

## 触发规则

1. **失败率阈值**：`failure_rate >= 0.5` 时触发降权建议
2. **连续失败阈值**：连续失败 `>= 3` 次时触发降权建议
3. **最小样本量**：调用次数 `< 3` 次时不触发（避免误判）
4. **优异表现**：失败率 `< 10%` 且调用次数 `>= 6` 时触发提权建议

## 消费方式

编排引擎（`services/agent/workflow.py`）在调度 Agent 前：

1. 调用反思器获取最新调整建议
2. 将 `new_weight` 应用到 Agent 选择概率中
3. 对 `flag_for_review` 类型的 Agent 临时禁用并发送告警

## 设计原则

- 反思器是**纯读取+分析**服务，不直接修改 Agent 配置或数据库
- 调整建议通过日志记录，由编排层决定是否采纳
- 单次调整幅度上限 `MAX_WEIGHT_DELTA = 0.2`，防止剧烈波动
- 置信度 `confidence` 随样本量增长，`min(1.0, total_calls / 20)`
