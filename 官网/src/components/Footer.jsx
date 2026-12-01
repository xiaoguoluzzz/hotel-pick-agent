import { useEffect, useState } from 'react'
import LogoMark from './LogoMark.jsx'
import ContactModal from './ContactModal.jsx'
import { CONTACT_EMAIL } from '../data/content.js'

export default function Footer() {
  const [contactOpen, setContactOpen] = useState(false)

  useEffect(() => {
    const handler = () => setContactOpen(true)
    window.addEventListener('open-contact-modal', handler)
    return () => window.removeEventListener('open-contact-modal', handler)
  }, [])

  return (
    <>
      <footer className="footer">
        <div className="wrap footer__grid">
          <div className="footer__brand">
            <div className="footer__brand-row">
              <LogoMark size={28} />
              <strong>酒店优选智能体</strong>
            </div>
            <p>
              对话式酒店优选工具：澄清条件、采集公开信息、六维透明评分。只做推荐，不涉及预订与支付。
            </p>
            <p>
              推荐结果按来源标注「携程实采 / 示例数据」，价格与库存以第三方平台下单页为准。
            </p>
          </div>

          <div>
            <h3>产品</h3>
            <nav className="footer__links" aria-label="产品导航">
              <a href="/">首页</a>
              <a href="/demo.html">对话工作台</a>
              <a href="/features.html">产品功能</a>
              <a href="/faq.html">常见问题</a>
              <a href="/about.html">关于我们</a>
              <a href="/login.html">账号登录</a>
            </nav>
          </div>

          <div>
            <h3>合规与支持</h3>
            <nav className="footer__links" aria-label="合规与支持导航">
              <a href="/safety.html">安全与隐私</a>
              <a href="/privacy.html">隐私政策</a>
              <a href="/terms.html">用户协议</a>
              <button type="button" onClick={() => setContactOpen(true)}>
                问题反馈
              </button>
            </nav>
          </div>

          <div className="footer__contact">
            <h3>联系我们</h3>
            <p>问题反馈或数据权利咨询，欢迎留言或发邮件。</p>
            <div className="footer__contact-actions">
              <button
                type="button"
                className="btn btn--sm btn--light"
                onClick={() => setContactOpen(true)}
              >
                在线留言
              </button>
              <a
                className="footer__email-link"
                href={`mailto:${CONTACT_EMAIL}`}
              >
                {CONTACT_EMAIL}
              </a>
            </div>
          </div>
        </div>

        <div className="wrap footer__bottom">
          <span>© 2026 酒店优选智能体 · 保留所有权利</span>
          <span className="footer__status">
            <span className="footer__status-dot" aria-hidden="true" />
            只做推荐，不介入交易 · 游客可用 / 账号同步
          </span>
        </div>
      </footer>

      <ContactModal open={contactOpen} onClose={() => setContactOpen(false)} />
    </>
  )
}
