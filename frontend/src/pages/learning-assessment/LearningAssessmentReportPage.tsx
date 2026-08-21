import { useEffect, useState, type ReactNode } from 'react';
import {
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';

const PageHeader = ({ title, subtitle }: { title: string; subtitle?: string }) => (
  <div className="mb-6">
    <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
    {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
  </div>
);

// 评估报告页内卡片组件（带标题的区块容器）
const Card = ({ title, children }: { title?: string; children: ReactNode }) => (
  <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
    {title && <h3 className="mb-3 text-sm font-medium text-slate-700">{title}</h3>}
    {children}
  </div>
);

// Mock 数据（API 不可用时使用）
const mockData = {
  overallScore: 78,
  dimensions: [
    { subject: 'Python 基础', score: 85, fullMark: 100 },
    { subject: '数据结构', score: 72, fullMark: 100 },
    { subject: '机器学习', score: 68, fullMark: 100 },
    { subject: '深度学习', score: 55, fullMark: 100 },
    { subject: '算法思维', score: 90, fullMark: 100 },
    { subject: '项目实践', score: 70, fullMark: 100 },
  ],
  trends: [
    { date: '07/01', score: 45 },
    { date: '07/08', score: 52 },
    { date: '07/15', score: 58 },
    { date: '07/22', score: 63 },
    { date: '07/29', score: 70 },
    { date: '08/05', score: 78 },
  ],
  summary: '整体学习效果良好，Python 基础和算法思维表现突出，深度学习和机器学习仍有提升空间。建议加强反向传播和模型调参的练习。',
};

// 能力演化曲线 Mock 数据（持续学习创新点）
const mockEvolutionData = [
  { week: '第1周', 'Python 基础': 45, '数据结构': 38, '机器学习': 30, '深度学习': 25, '算法思维': 50 },
  { week: '第2周', 'Python 基础': 52, '数据结构': 44, '机器学习': 35, '深度学习': 30, '算法思维': 55 },
  { week: '第3周', 'Python 基础': 58, '数据结构': 50, '机器学习': 42, '深度学习': 36, '算法思维': 62 },
  { week: '第4周', 'Python 基础': 65, '数据结构': 55, '机器学习': 48, '深度学习': 40, '算法思维': 68 },
  { week: '第5周', 'Python 基础': 72, '数据结构': 60, '机器学习': 52, '深度学习': 45, '算法思维': 74 },
  { week: '第6周', 'Python 基础': 78, '数据结构': 65, '机器学习': 58, '深度学习': 50, '算法思维': 80 },
  { week: '第7周', 'Python 基础': 82, '数据结构': 70, '机器学习': 63, '深度学习': 53, '算法思维': 85 },
  { week: '第8周', 'Python 基础': 85, '数据结构': 72, '机器学习': 68, '深度学习': 55, '算法思维': 90 },
];
const evolutionColors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'];

export function LearningAssessmentReportPage(): JSX.Element {
  const [data, setData] = useState<typeof mockData | null>(null);
  const [loading, setLoading] = useState(true);
  const [evolutionData, setEvolutionData] = useState(mockEvolutionData);

  useEffect(() => {
    // 获取画像趋势数据用于能力演化曲线
    fetch('/api/v1/continuous-learning/profile-trend?weeks=8')
      .then((res) => res.ok ? res.json() : Promise.reject())
      .then((trendData: { weekly_data?: Array<{ dimension_key: string; dimension_name: string; weekly_changes: Array<{ week: number; score: number }> }> }) => {
        if (trendData.weekly_data && trendData.weekly_data.length > 0) {
          // 将后端数据转换为图表所需格式
          const weekCount = trendData.weekly_data[0]?.weekly_changes?.length ?? 8;
          const chartData: Array<Record<string, string | number>> = [];
          for (let i = 0; i < weekCount; i++) {
            const row: Record<string, string | number> = { week: `第${i + 1}周` };
            for (const dim of trendData.weekly_data) {
              const change = dim.weekly_changes?.[i];
              row[dim.dimension_name] = change?.score ?? 0;
            }
            chartData.push(row);
          }
          setEvolutionData(chartData as typeof mockEvolutionData);
        }
      })
      .catch(() => { /* API 不可用时使用 Mock 数据 */ });

    // 调用 API
    fetch('/api/v1/assessment/report')
      .then((res) => {
        if (!res.ok) throw new Error('API 请求失败');
        return res.json();
      })
      .then((raw) => {
        // 将后端 snake_case 响应映射为页面渲染所需的字段结构
        const dimensions = Array.isArray(raw.dimensions)
          ? raw.dimensions.map((item: { name?: string; key?: string; score?: number }) => ({
              subject: item.name ?? item.key ?? '未命名维度',
              score: item.score ?? 0,
              fullMark: 100,
            }))
          : [];
        const trends = Array.isArray(raw.progress_trend)
          ? raw.progress_trend.map((item: { label?: string; score?: number }) => ({
              date: item.label ?? '',
              score: item.score ?? 0,
            }))
          : [];
        const summary =
          Array.isArray(raw.recommendations) && raw.recommendations.length > 0
            ? raw.recommendations.join('；')
            : raw.overall_level ?? '暂无总结';
        setData({
          overallScore: raw.overall_score ?? 0,
          dimensions,
          trends,
          summary,
        });
        setLoading(false);
      })
      .catch((err) => {
        console.warn('API 调用失败，使用 Mock 数据:', err);
        setData(mockData);
        setLoading(false);
      });
  }, []);

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="text-center">
          <div className="inline-block h-8 w-8 animate-spin rounded-full border-3 border-blue-500 border-t-transparent"></div>
          <p className="mt-2 text-slate-500">加载评估报告中...</p>
        </div>
      </div>
    );
  }

  if (!data) {
    return <div className="text-center text-red-500">加载失败，请稍后重试</div>;
  }

  return (
    <div className="space-y-6 px-6 pb-8">
      <PageHeader title="学习效果评估报告" subtitle="综合评估你的学习成果" />

      {/* 总体评分卡片 */}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <div className="text-center">
            <p className="text-sm text-slate-500">总体评分</p>
            <p className={`text-5xl font-bold ${data.overallScore >= 80 ? 'text-green-600' : data.overallScore >= 60 ? 'text-yellow-600' : 'text-red-600'}`}>
              {data.overallScore}
            </p>
            <p className="text-sm text-slate-500">满分 100 分</p>
          </div>
        </Card>
        <Card>
          <div className="text-center">
            <p className="text-sm text-slate-500">评估维度</p>
            <p className="text-3xl font-bold text-slate-900">{data.dimensions.length}</p>
            <p className="text-sm text-slate-500">个维度综合评估</p>
          </div>
        </Card>
        <Card>
          <div className="text-center">
            <p className="text-sm text-slate-500">趋势</p>
            <p className="text-3xl font-bold text-green-600">📈 进步中</p>
            <p className="text-sm text-slate-500">
              较首月提升 {data.trends[data.trends.length - 1]?.score - data.trends[0]?.score} 分
            </p>
          </div>
        </Card>
      </div>

      {/* 雷达图 + 趋势图 */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="各维度能力评估">
          <ResponsiveContainer width="100%" height={320}>
            <RadarChart data={data.dimensions}>
              <PolarGrid stroke="#e2e8f0" />
              <PolarAngleAxis dataKey="subject" tick={{ fontSize: 11, fill: '#475569' }} />
              <PolarRadiusAxis angle={30} domain={[0, 100]} tick={{ fontSize: 11, fill: '#94a3b8' }} />
              <Radar name="得分" dataKey="score" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.25} strokeWidth={2} />
            </RadarChart>
          </ResponsiveContainer>
        </Card>

        <Card title="学习趋势">
          <ResponsiveContainer width="100%" height={320}>
            <LineChart data={data.trends}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#475569' }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#94a3b8' }} />
              <Tooltip />
              <Line type="monotone" dataKey="score" stroke="#3b82f6" strokeWidth={2.5} dot={{ fill: '#3b82f6', r: 4 }} />
            </LineChart>
          </ResponsiveContainer>
        </Card>
      </div>

      {/* 持续学习创新点：能力演化曲线图 */}
      <Card title="📈 能力演化曲线">
        <p className="mb-3 text-xs text-slate-500">按周追踪各学习维度的能力变化趋势，数据来源于画像系统的周度聚合</p>
        <ResponsiveContainer width="100%" height={360}>
          <LineChart data={evolutionData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="week" tick={{ fontSize: 11, fill: '#475569' }} />
            <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#94a3b8' }} />
            <Tooltip />
            <Legend />
            {Object.keys(evolutionData[0] ?? {}).filter((k) => k !== 'week').map((dim, idx) => (
              <Line
                key={dim}
                type="monotone"
                dataKey={dim}
                stroke={evolutionColors[idx % evolutionColors.length]}
                strokeWidth={2}
                dot={{ r: 3 }}
                activeDot={{ r: 5 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </Card>

      <Card title="📋 评估总结">
        <div className="space-y-4">
          <div className="rounded-lg bg-slate-50 p-4 text-sm leading-7 text-slate-700">
            <p>{data.summary}</p>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-lg bg-green-50 p-3 border border-green-100">
              <p className="font-medium text-green-700">✅ 优势领域</p>
              <p className="text-sm text-green-600">
                {data.dimensions.filter(d => d.score >= 80).map(d => d.subject).join('、') || '暂无'}
              </p>
            </div>
            <div className="rounded-lg bg-yellow-50 p-3 border border-yellow-100">
              <p className="font-medium text-yellow-700">⚠️ 待提升</p>
              <p className="text-sm text-yellow-600">
                {data.dimensions.filter(d => d.score < 60).map(d => d.subject).join('、') || '继续保持！'}
              </p>
            </div>
            <div className="rounded-lg bg-blue-50 p-3 border border-blue-100">
              <p className="font-medium text-blue-700">🎯 建议</p>
              <p className="text-sm text-blue-600">每周 2 次模型调参练习</p>
            </div>
          </div>
        </div>
      </Card>
    </div>
  );
}
