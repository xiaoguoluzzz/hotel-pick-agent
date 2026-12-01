import { usePageTitle } from '../lib/usePageTitle.js'
import { CONTACT_EMAIL } from '../data/content.js'
import { IconArrowRight } from '../components/Icons.jsx'

const FLOW = [
  { name: '你', note: '可免登录匿名试用，或用邮箱账号跨设备同步偏好与历史' },
  { name: '酒店优选智能体', note: '只保留解析所需的对话与条件，按账号或匿名标识严格隔离' },
  { name: '大模型服务', note: '仅接收必要文本，境内合规服务，不发送账号身份信息' },
  { name: '酒店平台', note: '跳转查看详情，下单在平台完成' },
]

const DATA_CARDS = [
  {
    title: '游客可用，账号可选',
    body: '无需注册即可免登录试用；如需保存历史会话与跨设备同步偏好，可用邮箱免费注册账号。登录密码采用高强度加盐哈希（scrypt）存储，不保存明文。',
  },
  {
    title: '会话隔离，凭据可控',
    body: '用户数据按账号严格隔离，仅本人可查看或删除历史会话；修改密码后其他设备的登录态将立即失效。',
  },
  {
    title: '一键清除与永久注销',
    body: '你可以随时一键清空住宿偏好、删除单条历史会话，或在个人中心验证密码后永久注销账号——账号、偏好与全部历史会话将同步永久删除。',
  },
]

const SOURCE_CARDS = [
  {
    title: '只使用公开可见的信息',
    body: '名称、价格、评分、位置、设施标签、点评摘要——全部来自平台公开页面，不读取登录后才可见的内容。',
  },
  {
    title: '尊重平台规则',
    body: '不存储、不传播受版权保护的图片与点评全文；如果平台条款不允许此类使用，会降级为跳转比价模式。',
  },
  {
    title: '价格以下单页为准',
    body: '推荐结果基于查询时获取的信息，价格与库存可能随后变化；预订与支付都在平台完成，以平台页面显示为准。',
  },
]

const GUARD_CARDS = [
  {
    title: '内容安全审核',
    body: '对输入与生成内容进行敏感词过滤与模型审核，不生成、不传播违法违规内容。',
  },
  {
    title: '防滥用限流',
    body: '按浏览器匿名标识限制请求频率与查询额度，防止资源滥用，保障服务稳定。',
  },
]

export default function Safety() {
  usePageTitle('安全与隐私')

  return (
    <>
      <section className="safety-hero bg-grid-light">
        <div className="wrap">
          <div className="page-head" style={{ paddingTop: 0 }}>
            <h1>数据的事，说清楚</h1>
            <p className="lead">
              游客可用、账号可控、只读公开信息、随时清空注销——这是我们对自己的约束，也是你用起来可以放心的理由。
            </p>
          </div>

          <div className="flow" aria-label="数据流向示意">
            {FLOW.map((n, i) => (
              <div style={{ display: 'contents' }} key={n.name}>
                <div className="flow__node">
                  <strong>{n.name}</strong>
                  <span>{n.note}</span>
                </div>
                {i < FLOW.length - 1 && (
                  <span className="flow__arrow" aria-hidden="true">
                    <IconArrowRight size={18} />
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      <div className="wrap">
        <section className="about-sec">
          <div className="sec-head">
            <h2>你的数据：存什么、存多久、怎么删</h2>
          </div>
          <div className="card-grid">
            {DATA_CARDS.map((b) => (
              <article className="safety-card" key={b.title}>
                <h3>{b.title}</h3>
                <p>{b.body}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="about-sec">
          <div className="sec-head">
            <h2>信息从哪里来</h2>
          </div>
          <div className="card-grid">
            {SOURCE_CARDS.map((b) => (
              <article className="safety-card" key={b.title}>
                <h3>{b.title}</h3>
                <p>{b.body}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="about-sec">
          <div className="sec-head">
            <h2>内容安全与防滥用</h2>
          </div>
          <div className="values-grid">
            {GUARD_CARDS.map((b) => (
              <article className="safety-card" key={b.title}>
                <h3>{b.title}</h3>
                <p>{b.body}</p>
              </article>
            ))}
          </div>
          <div className="doc__note" style={{ marginTop: 26, maxWidth: '58em' }}>
            本网站不接入第三方广告与跨站统计脚本；你注册的账号资料、会话记录及「联系我们」表单留言均存储在本产品自建数据库中，仅用于提供对话推荐与回复反馈，可随时在个人中心永久注销或来信要求删除。
            关于产品内信息处理的完整条款，请查看
            <a href="/privacy.html">隐私政策</a>与
            <a href="/terms.html">用户协议</a>；有疑问或需要行使个人信息相关权利，请发邮件到{' '}
            <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>。
          </div>
        </section>
      </div>
    </>
  )
}
