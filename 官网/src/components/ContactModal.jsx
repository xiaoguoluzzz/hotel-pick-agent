import { useEffect, useState } from 'react'
import { api } from '../lib/api.js'
import { CONTACT_EMAIL } from '../data/content.js'
import { IconClose } from './Icons.jsx'

export default function ContactModal({ open, onClose }) {
  const [form, setForm] = useState({ name: '', email: '', content: '', website: '' })
  const [state, setState] = useState('idle') // idle | sending | done | error
  const [error, setError] = useState('')

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null

  const update = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  const submit = async (e) => {
    e.preventDefault()
    if (state === 'sending') return
    setState('sending')
    setError('')
    try {
      await api.sendMessage(form)
      setState('done')
      setForm({ name: '', email: '', content: '', website: '' })
    } catch (err) {
      setState('error')
      setError(
        err.status === 422
          ? '请检查邮箱格式和留言内容是否填写正确。'
          : '提交失败，请稍后再试，或直接发邮件给我们。',
      )
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="contact-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="modal-card">
        <div className="modal-card__head">
          <h2 id="contact-modal-title">联系产品团队</h2>
          <button
            type="button"
            className="modal-card__close"
            onClick={onClose}
            aria-label="关闭窗口"
          >
            <IconClose size={16} />
          </button>
        </div>
        <div className="modal-card__body">
          {state === 'done' ? (
            <div className="contact-form--done">
              <p>已收到你的留言，我们会尽快通过邮箱回复。</p>
              <div style={{ display: 'flex', gap: 10 }}>
                <button
                  type="button"
                  className="btn btn--sm"
                  onClick={() => {
                    setState('idle')
                    onClose()
                  }}
                >
                  完成
                </button>
                <button
                  type="button"
                  className="btn btn--ghost btn--sm"
                  onClick={() => setState('idle')}
                >
                  再写一条
                </button>
              </div>
            </div>
          ) : (
            <>
              <p className="modal-card__desc">
                使用中遇到问题、想提产品建议，或需要行使个人信息相关权利，留言会直接送达产品组，我们尽快回复。
              </p>
              <form className="contact-form" onSubmit={submit}>
                <div className="contact-form__row">
                  <label>
                    称呼
                    <input
                      value={form.name}
                      onChange={update('name')}
                      maxLength={30}
                      placeholder="可不填"
                    />
                  </label>
                  <label>
                    邮箱 *
                    <input
                      type="email"
                      required
                      value={form.email}
                      onChange={update('email')}
                      maxLength={120}
                      placeholder="用于回信"
                    />
                  </label>
                </div>
                <label>
                  留言内容 *
                  <textarea
                    required
                    value={form.content}
                    onChange={update('content')}
                    maxLength={2000}
                    rows={4}
                    placeholder="遇到了什么问题，或想提什么建议？"
                  />
                </label>
                <input
                  className="contact-form__hp"
                  tabIndex={-1}
                  autoComplete="off"
                  value={form.website}
                  onChange={update('website')}
                  aria-hidden="true"
                />
                {state === 'error' && <p className="contact-form__error">{error}</p>}
                <div className="contact-form__actions">
                  <button
                    type="submit"
                    className="btn btn--sm"
                    disabled={state === 'sending'}
                  >
                    {state === 'sending' ? '提交中…' : '发送留言'}
                  </button>
                  <a href={`mailto:${CONTACT_EMAIL}`}>或直接发邮件至 {CONTACT_EMAIL}</a>
                </div>
              </form>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
