import { useEffect, useState } from 'react'
import { api } from '../lib/api.js'
import { IconClose, IconEye, IconKey, IconLock } from './Icons.jsx'

export const PROVIDER_PRESETS = [
  {
    id: 'deepseek',
    label: 'DeepSeek（推荐）',
    shortLabel: 'DeepSeek',
    baseUrl: 'https://api.deepseek.com',
    model: 'deepseek-chat',
    hint: '在 platform.deepseek.com 创建 API Key',
  },
  {
    id: 'qwen',
    label: '通义千问',
    shortLabel: '通义千问',
    baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    model: 'qwen-plus',
    hint: '在阿里云百炼控制台获取 API Key',
  },
  {
    id: 'kimi',
    label: 'Kimi',
    shortLabel: 'Kimi',
    baseUrl: 'https://api.moonshot.cn/v1',
    model: 'moonshot-v1-8k',
    hint: '在 platform.moonshot.cn 获取 API Key',
  },
  {
    id: 'glm',
    label: '智谱 GLM',
    shortLabel: '智谱 GLM',
    baseUrl: 'https://open.bigmodel.cn/api/paas/v4',
    model: 'glm-4-flash',
    hint: '在 open.bigmodel.cn 获取 API Key',
  },
  {
    id: 'custom',
    label: 'OpenAI / 自定义',
    shortLabel: '自定义',
    baseUrl: 'https://api.openai.com/v1',
    model: 'gpt-4o-mini',
    hint: '支持任意兼容 OpenAI /chat/completions 协议的服务',
  },
]

export function getProviderLabel(providerId) {
  const found = PROVIDER_PRESETS.find((p) => p.id === providerId)
  return found ? found.shortLabel : providerId || 'DeepSeek'
}

export default function ApiConfigModal({
  open,
  onClose,
  initialStatus,
  onSaved,
  forceSetup = false,
}) {
  const [provider, setProvider] = useState('deepseek')
  const [apiKey, setApiKey] = useState('')
  const [baseUrl, setBaseUrl] = useState(PROVIDER_PRESETS[0].baseUrl)
  const [model, setModel] = useState(PROVIDER_PRESETS[0].model)
  const [showKey, setShowKey] = useState(false)
  const [busy, setBusy] = useState('') // '' | 'testing' | 'saving'
  const [feedback, setFeedback] = useState({ type: '', text: '' })

  useEffect(() => {
    if (!open) return
    const initProvider = initialStatus?.provider || 'deepseek'
    const preset =
      PROVIDER_PRESETS.find((p) => p.id === initProvider) || PROVIDER_PRESETS[0]
    setProvider(initProvider)
    setApiKey('')
    setBaseUrl(initialStatus?.base_url || preset.baseUrl)
    setModel(initialStatus?.model || preset.model)
    setShowKey(false)
    setBusy('')
    setFeedback({ type: '', text: '' })
  }, [open, initialStatus])

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => {
      if (e.key === 'Escape' && !busy) onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, busy, onClose])

  if (!open) return null

  const currentPreset =
    PROVIDER_PRESETS.find((p) => p.id === provider) || PROVIDER_PRESETS[0]
  const hasSavedKey = Boolean(initialStatus?.api_key_masked)

  const handleSelectPreset = (preset) => {
    if (busy) return
    setProvider(preset.id)
    setBaseUrl(preset.baseUrl)
    setModel(preset.model)
    setFeedback({ type: '', text: '' })
  }

  const buildPayload = () => ({
    provider,
    api_key: apiKey.trim(),
    base_url: baseUrl.trim(),
    model: model.trim(),
  })

  const validateInputs = () => {
    if (!apiKey.trim() && !hasSavedKey) {
      setFeedback({ type: 'error', text: '请填写你的大模型 API Key。' })
      return false
    }
    if (!baseUrl.trim()) {
      setFeedback({ type: 'error', text: '请填写 API 接口地址（Base URL）。' })
      return false
    }
    if (!model.trim()) {
      setFeedback({ type: 'error', text: '请填写模型名称（Model）。' })
      return false
    }
    return true
  }

  const handleTestOnly = async () => {
    if (busy || !validateInputs()) return
    setBusy('testing')
    setFeedback({ type: '', text: '' })
    try {
      const res = await api.desktopTestLlm(buildPayload())
      setFeedback({
        type: 'ok',
        text: `✓ 连接成功（${res.latency_ms} ms）`,
      })
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err.message || '连接测试失败，请核对密钥与接口地址。',
      })
    } finally {
      setBusy('')
    }
  }

  const handleTestAndSave = async (e) => {
    e?.preventDefault?.()
    if (busy || !validateInputs()) return
    setBusy('saving')
    setFeedback({ type: '', text: '' })
    const payload = buildPayload()
    try {
      const res = await api.desktopTestLlm(payload)
      const saved = await api.desktopSaveLlm(payload)
      setFeedback({
        type: 'ok',
        text: `✓ 连接成功（${res.latency_ms} ms），已保存至本机`,
      })
      onSaved?.(saved)
      onClose?.()
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err.message || '测试或保存失败，请检查配置。',
      })
    } finally {
      setBusy('')
    }
  }

  const handleDirectSave = async () => {
    if (busy || !validateInputs()) return
    setBusy('saving')
    setFeedback({ type: '', text: '' })
    try {
      const saved = await api.desktopSaveLlm(buildPayload())
      onSaved?.(saved)
      onClose?.()
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err.message || '保存失败，请检查配置。',
      })
    } finally {
      setBusy('')
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="api-config-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget && !busy) onClose?.()
      }}
    >
      <div className="modal-card modal-card--wide">
        <div className="modal-card__head">
          <div className="api-modal__title-row">
            <IconKey size={17} />
            <h2 id="api-config-modal-title">大模型 API 设置</h2>
            {forceSetup && <span className="tag tag--yellow">首次启动必配</span>}
          </div>
          <button
            type="button"
            className="modal-card__close"
            onClick={() => !busy && onClose?.()}
            aria-label="关闭窗口"
            disabled={Boolean(busy)}
          >
            <IconClose size={16} />
          </button>
        </div>

        <form className="modal-card__body" onSubmit={handleTestAndSave}>
          <p className="modal-card__desc">
            选择常用大模型服务商，填入你自己的 API Key 即可在桌面端不限次数使用。
          </p>

          <div className="auth-field">
            <span>选择服务商预设</span>
            <div className="api-presets" role="group" aria-label="服务商预设">
              {PROVIDER_PRESETS.map((p) => {
                const active = provider === p.id
                return (
                  <button
                    key={p.id}
                    type="button"
                    className={`api-preset-btn${active ? ' is-active' : ''}`}
                    aria-pressed={active}
                    onClick={() => handleSelectPreset(p)}
                    disabled={Boolean(busy)}
                  >
                    {p.label}
                  </button>
                )
              })}
            </div>
          </div>

          <div className="auth-field">
            <label htmlFor="desktop-api-key">API Key</label>
            <div className="api-key-row">
              <input
                id="desktop-api-key"
                type={showKey ? 'text' : 'password'}
                autoComplete="off"
                spellCheck={false}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={
                  hasSavedKey
                    ? `已保存 ${initialStatus.api_key_masked}（留空则保留原密钥）`
                    : '输入你的 API Key（如 sk-...）'
                }
                disabled={Boolean(busy)}
              />
              <button
                type="button"
                className="btn btn--sm btn--ghost api-key-toggle"
                onClick={() => setShowKey((v) => !v)}
                disabled={Boolean(busy)}
                aria-label={showKey ? '隐藏密钥' : '显示密钥'}
              >
                <IconEye size={14} />
                {showKey ? '隐藏' : '显示'}
              </button>
            </div>
            <span className="api-field-hint">{currentPreset.hint}</span>
          </div>

          <div className="account-form-row">
            <label className="auth-field">
              <span>API 接口地址（Base URL）</span>
              <input
                type="text"
                spellCheck={false}
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="https://api.deepseek.com"
                disabled={Boolean(busy)}
              />
            </label>

            <label className="auth-field">
              <span>模型名称（Model）</span>
              <input
                type="text"
                spellCheck={false}
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder="deepseek-chat"
                disabled={Boolean(busy)}
              />
            </label>
          </div>

          <div className="api-local-note">
            <IconLock size={14} />
            <span>
              密钥仅保存在你的电脑本地 <code>data/llm_config.json</code>，绝不上传任何第三方或官网服务器。
            </span>
          </div>

          {feedback.text && (
            <div
              className={`api-feedback api-feedback--${feedback.type}`}
              role="status"
            >
              {feedback.text}
            </div>
          )}

          <div className="api-modal__actions">
            <div className="api-modal__actions-main">
              <button
                type="button"
                className="btn btn--sm btn--ghost"
                onClick={handleTestOnly}
                disabled={Boolean(busy)}
              >
                {busy === 'testing' ? '探测中…' : '测试连通性'}
              </button>
              <button type="submit" className="btn btn--sm" disabled={Boolean(busy)}>
                {busy === 'saving' ? '测试并保存中…' : '测试并保存'}
              </button>
            </div>
            <button
              type="button"
              className="btn-link"
              onClick={handleDirectSave}
              disabled={Boolean(busy)}
            >
              跳过测试直接保存
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
