import { useState } from 'react';
import { Star, Send, Loader2 } from 'lucide-react';

type AiFeedbackProps = {
  /** AI 输出的关联标识（教案ID、批改记录ID等） */
  aiOutputId: string;
  /** AI 输出类型 */
  aiOutputType: 'lesson_plan' | 'grading' | 'diagnosis' | 'recommendation';
  /** 提交成功后的回调 */
  onSuccess?: () => void;
};

const primaryButtonClass = 'inline-flex items-center gap-1.5 rounded-md bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-zinc-700 disabled:opacity-50';

/**
 * AI 输出评分组件：1-5 星快速评分 + 可选文字改进意见。
 * 持续学习创新点：用于 RLHF 反馈收集，支撑系统持续优化。
 */
export function AiFeedbackWidget({ aiOutputId, aiOutputType, onSuccess }: AiFeedbackProps): JSX.Element {
  const [rating, setRating] = useState(0);
  const [hoverRating, setHoverRating] = useState(0);
  const [comment, setComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(): Promise<void> {
    if (rating === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch('/api/v1/continuous-learning/feedback/ai-output', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ai_output_id: aiOutputId,
          ai_output_type: aiOutputType,
          rating,
          comment: comment.trim() || null,
        }),
      });
      if (!res.ok) throw new Error('提交失败');
      setSubmitted(true);
      onSuccess?.();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  if (submitted) {
    return (
      <div className="rounded-lg border border-green-200 bg-green-50 p-3">
        <p className="text-sm text-green-700">感谢您的反馈！评分 {rating} 星已记录。</p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-zinc-200 bg-zinc-50 p-4">
      <p className="mb-2 text-xs font-semibold text-zinc-600">📝 为 AI 输出评分（帮助系统持续改进）</p>
      {/* 星级评分 */}
      <div className="flex items-center gap-1">
        {[1, 2, 3, 4, 5].map((star) => (
          <button
            key={star}
            type="button"
            className="rounded p-0.5 transition-colors hover:bg-zinc-200"
            onMouseEnter={() => setHoverRating(star)}
            onMouseLeave={() => setHoverRating(0)}
            onClick={() => setRating(star)}
          >
            <Star
              size={22}
              className={(hoverRating || rating) >= star ? 'fill-amber-400 text-amber-400' : 'text-zinc-300'}
            />
          </button>
        ))}
        {rating > 0 && <span className="ml-2 text-xs text-zinc-500">{rating} 星</span>}
      </div>
      {/* 文字意见输入 */}
      <textarea
        className="mt-3 w-full rounded-md border border-zinc-300 px-3 py-2 text-sm outline-none transition-colors focus:border-zinc-500"
        rows={2}
        placeholder="请指出 AI 输出可改进之处（选填）"
        value={comment}
        onChange={(e) => setComment(e.target.value)}
      />
      {error ? <p className="mt-1 text-xs text-red-600">{error}</p> : null}
      <div className="mt-2 flex items-center justify-between">
        <p className="text-xs text-zinc-400">您的反馈将用于优化 AI 模型输出质量</p>
        <button
          type="button"
          className={primaryButtonClass}
          disabled={rating === 0 || submitting}
          onClick={handleSubmit}
        >
          {submitting ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
          提交反馈
        </button>
      </div>
    </div>
  );
}
