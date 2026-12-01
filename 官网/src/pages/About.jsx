import { usePageTitle } from '../lib/usePageTitle.js'
import {
  IconBed,
  IconEye,
  IconChart,
  IconLock,
  IconChat,
} from '../components/Icons.jsx'

const EXEC_STATS = [
  { val: '2 分钟', label: '目标出榜时长' },
  { val: '30–50 家', label: '单次候选规模' },
  { val: '6 维公开', label: '可调透明评分' },
  { val: '0 竞价位', label: '无广告置顶' },
]

const VALUES = [
  {
    icon: <IconBed size={20} />,
    title: '只推荐，不交易',
    body: '止步于推荐与跳转，不涉及预订、支付与订单。',
  },
  {
    icon: <IconEye size={20} />,
    title: '公开信息为据',
    body: '仅使用平台公开页面信息，不读登录后内容。',
  },
  {
    icon: <IconChart size={20} />,
    title: '透明可解释',
    body: '逐家附六维明细与推荐理由，权重随时可调。',
  },
  {
    icon: <IconLock size={20} />,
    title: '数据你做主',
    body: '游客免登录可用，登录账号跨设备同步偏好与历史，随时一键清空或注销。',
  },
]

const PILLARS = [
  {
    icon: <IconChat size={22} />,
    title: '对话理解',
    body: '大模型解析口语需求与追问，按查询任务隔离上下文。',
    lead: true,
  },
  {
    icon: <IconEye size={22} />,
    title: '公开信息',
    body: '实时查询公开候选并去重，价格以平台下单页为准。',
  },
  {
    icon: <IconLock size={22} />,
    title: '数据安全',
    body: '密码高强度加盐哈希、用户会话严格隔离，随时可清除或注销。',
  },
]

export default function About() {
  usePageTitle('关于我们')

  return (
    <>
      <section className="statement bg-grid-dark">
        <div className="wrap">
          <h1>把选酒店这条路修直。</h1>
          <p className="lead">
            面向个人出行的对话式选店工具：说一句话，其余交给智能体。
          </p>
          <div className="about-stats">
            {EXEC_STATS.map((s) => (
              <div className="about-stat" key={s.label}>
                <span className="num">{s.val}</span>
                <span>{s.label}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <div className="wrap">
        <section className="about-sec">
          <div className="sec-head">
            <h2>问题不在没有选择，而在选择太贵</h2>
          </div>
          <p className="lead about-lead">
            传统选店需要在价格、位置、评分与点评间反复切换筛选，还常被推广位干扰。我们用大模型理解模糊需求、用透明的六维算法做客观排序，把选酒店变成一句话加一次确认的直路。
          </p>
        </section>

        <section className="about-sec">
          <div className="sec-head">
            <h2>四条产品原则</h2>
          </div>
          <div className="values-grid">
            {VALUES.map((v) => (
              <article className="value-card" key={v.title}>
                <span className="value-card__icon">{v.icon}</span>
                <div>
                  <h3>{v.title}</h3>
                  <p>{v.body}</p>
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="about-sec">
          <div className="sec-head">
            <h2>三大技术底座</h2>
          </div>
          <div className="pillars">
            {PILLARS.map((p) => (
              <div
                className={`pillar${p.lead ? ' pillar--lead' : ''}`}
                key={p.title}
              >
                <span className="pillar__icon">{p.icon}</span>
                <h3>{p.title}</h3>
                <p>{p.body}</p>
              </div>
            ))}
          </div>
        </section>
      </div>
    </>
  )
}
