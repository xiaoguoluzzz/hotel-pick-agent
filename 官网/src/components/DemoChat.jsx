import { useCallback, useEffect, useRef, useState } from 'react'
import { HOTELS, CITY_ALIASES } from '../data/hotels.js'
import { DEFAULT_WEIGHTS, scoreHotels, buildReason } from '../lib/score.js'
import { api, DESKTOP_DOWNLOAD_URL, getClientId } from '../lib/api.js'
import { getAuthToken, updateCachedUser } from '../lib/auth.js'
import RecommendCard from './RecommendCard.jsx'
import {
  IconAlert,
  IconBookmark,
  IconChat,
  IconCheck,
  IconCompare,
  IconDownload,
  IconEdit,
  IconScale,
  IconSearch,
  IconSliders,
  IconSpark,
} from './Icons.jsx'

let idSeq = 0
const nid = () => ++idSeq

const NUM_CN = {
  一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10,
}

const AREA_RE =
  /(西湖|外滩|静安|梧桐|苏河湾|陆家嘴|宽窄巷子|锦里|春熙路|浣花溪|胡同|三里屯|中关村|珠江新城|荔湾|白云山|湖滨|龙井|西溪|黄龙|钱江新城)(附近|周边|一带)?/

const DATE_RE =
  /((下|本)?(周|星期|礼拜)[一二三四五六日天](到|至|—|－|-|~)?(下|本)?(周|星期|礼拜)?[一二三四五六日天]?|大后天|后天|明天|今天)/

function parseText(text) {
  const found = {}
  for (const [city, aliases] of Object.entries(CITY_ALIASES)) {
    if (aliases.some((a) => text.includes(a))) {
      found.city = city
      break
    }
  }
  const areaMatch = text.match(AREA_RE)
  if (areaMatch) found.area = areaMatch[1] + (areaMatch[2] || '')
  const dateMatch = text.match(DATE_RE)
  if (dateMatch) found.dates = dateMatch[1]
  const guestMatch = text.match(/([0-9一二两三四五六七八九十])\s*(?:个)?人/)
  if (guestMatch) found.guests = NUM_CN[guestMatch[1]] ?? parseInt(guestMatch[1], 10)
  else if (/独自|一个人/.test(text)) found.guests = 1
  else if (/俩|情侣|两个人/.test(text)) found.guests = 2
  const numbers = text.match(/\d{2,5}/g)
  if (numbers) {
    const budget = numbers
      .map((n) => parseInt(n, 10))
      .find((n) => n >= 100 && n <= 20000)
    if (budget) found.budget = budget
  }
  const facilities = []
  if (/含早|早餐/.test(text)) facilities.push('含早餐')
  if (/泳池|游泳/.test(text)) facilities.push('泳池')
  if (/健身/.test(text)) facilities.push('健身房')
  if (/停车/.test(text)) facilities.push('免费停车')
  if (/地铁/.test(text)) facilities.push('近地铁')
  if (facilities.length) found.facilities = facilities
  return found
}

function mergeSlots(prev, found) {
  const next = { ...prev, ...found }
  if (found.facilities) {
    next.facilities = Array.from(
      new Set([...(prev.facilities || []), ...found.facilities]),
    )
  }
  return next
}

function computeRanked(slots, weights) {
  let pool = HOTELS.filter((h) => h.city === slots.city)
  let relaxed = false
  if (slots.budget) {
    const strict = pool.filter((h) => h.price <= slots.budget)
    if (strict.length >= 3) {
      pool = strict
    } else if (pool.length) {
      relaxed = true
      pool = [...pool].sort((a, b) => a.price - b.price).slice(0, 3)
    }
  }
  const ranked = scoreHotels(pool, weights)
  return { ranked, relaxed }
}

function slotsToRows(slots) {
  return [
    ['目的地', `${slots.city}${slots.area ? ` · ${slots.area}` : ' · 市中心'}`],
    ['日期', slots.dates || '下周三 – 周五'],
    ['人数', `${slots.guests || 2} 人`],
    ['预算', slots.budget ? `≤ ¥${slots.budget}/晚` : '不限'],
    [
      '要求',
      slots.facilities && slots.facilities.length
        ? slots.facilities.join('、')
        : '无特别要求',
    ],
  ]
}

function slotsToChips(slots) {
  const chips = []
  if (slots.city) {
    chips.push(['目的地', slots.city + (slots.area ? ` · ${slots.area}` : '')])
  }
  if (slots.dates) chips.push(['日期', slots.dates])
  if (slots.guests) chips.push(['人数', `${slots.guests} 人`])
  if (slots.budget) chips.push(['预算', `≤ ¥${slots.budget}/晚`])
  if (slots.facilities && slots.facilities.length) {
    chips.push(['要求', slots.facilities.join('、')])
  }
  return chips
}

const COLLECT_STAGES = [
  { at: 550, text: (city) => `整理查询：${city} → 携程` },
  { at: 1250, text: () => '检索候选：42 家' },
  { at: 2150, text: () => '获取详情：32/42' },
  { at: 2850, text: () => '清洗去重：剔除 3 家' },
  { at: 3500, text: () => '候选集就绪：39 家进入评分' },
]

function CollectFlow({ city, completed, onDone }) {
  const [doneCount, setDoneCount] = useState(
    completed ? COLLECT_STAGES.length : 0,
  )
  const fired = useRef(false)

  useEffect(() => {
    if (completed) return undefined
    const timers = COLLECT_STAGES.map((s, i) =>
      setTimeout(() => setDoneCount(i + 1), s.at),
    )
    const finish = setTimeout(() => {
      if (!fired.current) {
        fired.current = true
        onDone()
      }
    }, 3950)
    return () => {
      timers.forEach((t) => clearTimeout(t))
      clearTimeout(finish)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [completed])

  const pct = Math.round((doneCount / COLLECT_STAGES.length) * 100)

  return (
    <div className="collect-box" aria-live="polite">
      <div className="collect-box__head">
        <span>
          {completed ? '查询完成' : '查询中'} · {city}
        </span>
        <span className="num">{pct}%</span>
      </div>
      <div className="collect-box__bar">
        <div className="collect-box__fill" style={{ width: `${pct}%` }} />
      </div>
      <div className="collect-box__log">
        {COLLECT_STAGES.slice(0, doneCount).map((s, i) => (
          <span className="ok" key={i}>
            <IconCheck size={14} /> {s.text(city)}
          </span>
        ))}
        {!completed && doneCount < COLLECT_STAGES.length && (
          <span>… 正在执行</span>
        )}
      </div>
    </div>
  )
}

const SUGGESTIONS = [
  '下周三到周五，杭州西湖附近，两个人，预算 400 以内，要含早餐',
  '上海外滩，周五住一晚，两个人，预算 500',
]

// 初始示例：从头展示完整闭环（首屏无截断残片），向下可继续浏览或直接开始真实对话
function transcriptMessages() {
  const slots = {
    city: '杭州',
    area: '西湖附近',
    dates: '下周三到周五',
    guests: 2,
    budget: 400,
    facilities: ['含早餐'],
  }
  const { ranked } = computeRanked(slots, DEFAULT_WEIGHTS)
  return [
    {
      id: nid(),
      role: 'user',
      text: '下周三到周五，杭州西湖附近，两个人，预算 400 以内，要含早餐。',
    },
    {
      id: nid(),
      role: 'bot',
      kind: 'confirm',
      rows: slotsToRows(slots),
      completed: true,
    },
    {
      id: nid(),
      role: 'bot',
      kind: 'text',
      text: '查询完成，39 家候选进入六维评分。以下为 Top 1 详细评分卡（共输出 Top 3 与备选清单）：',
    },
    {
      id: nid(),
      role: 'bot',
      kind: 'results',
      relaxed: false,
      interactive: false,
      items: ranked.slice(0, 1).map((h) => ({
        hotel: h,
        reason: buildReason(ranked, h),
      })),
    },
    {
      id: nid(),
      role: 'system',
      text: '以上为完整对话示例 · 点击下方快捷问题或输入你的需求，即可亲自体验',
    },
  ]
}

function hasMemory(m) {
  if (!m || typeof m !== 'object') return false
  return Boolean(
    (Array.isArray(m.likes_facilities) && m.likes_facilities.length) ||
      m.prefer_near_metro ||
      m.typical_budget ||
      m.note,
  )
}

function hydrateSessionMessages(rows) {
  let lastRecIdx = -1
  rows.forEach((row, idx) => {
    if (
      row.role === 'assistant' &&
      Array.isArray(row.parsed?.recommendations) &&
      row.parsed.recommendations.length > 0
    ) {
      lastRecIdx = idx
    }
  })

  const ui = []
  rows.forEach((row, idx) => {
    if (row.role === 'user') {
      ui.push({ id: nid(), role: 'user', text: row.content })
      return
    }
    const parsed = row.parsed || {}
    if (Array.isArray(parsed.agent_trace) && parsed.agent_trace.length) {
      ui.push({
        id: nid(),
        role: 'bot',
        kind: 'trace',
        steps: parsed.agent_trace,
        live: false,
        mode: parsed.mode,
      })
    }
    if (row.content) {
      ui.push({ id: nid(), role: 'bot', kind: 'text', text: row.content })
    }
    if (parsed.card) {
      ui.push({ id: nid(), role: 'bot', kind: 'ask', card: parsed.card })
    }
    if (Array.isArray(parsed.recommendations) && parsed.recommendations.length) {
      ui.push({
        id: nid(),
        role: 'bot',
        kind: 'results',
        relaxed: Boolean(parsed.relaxed),
        interactive: idx === lastRecIdx,
        items: parsed.recommendations.map((h) => ({ hotel: h, reason: h.reason })),
      })
    }
  })

  return { ui, hasResults: lastRecIdx >= 0 }
}

export default function DemoChat({
  externalPrompt = null,
  tall = false,
  user = null,
  activeSessionId = null,
  resetKey = 0,
  onSessionSaved = null,
  onSessionReset = null,
  desktopMode = false,
  onRequireApiKey = null,
  onPrefsChanged = null,
}) {
  const isCleanMode = Boolean(user) || desktopMode
  const [mode, setMode] = useState(() => (isCleanMode ? 'live' : 'transcript'))
  const [messages, setMessages] = useState(() =>
    isCleanMode ? [] : transcriptMessages(),
  )
  const [phase, setPhase] = useState('start')
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [memory, setMemory] = useState(() => (hasMemory(user?.prefs) ? user.prefs : null))
  const [quota, setQuota] = useState(null)
  const slotsRef = useRef({})
  const weightsRef = useRef({ ...DEFAULT_WEIGHTS })
  const rankedRef = useRef([])
  const logRef = useRef(null)
  const backendRef = useRef('unknown')
  const sessionRef = useRef(null)
  const lastExternalIdRef = useRef(null)
  const lastResetKeyRef = useRef(resetKey)

  const refreshQuota = useCallback(() => {
    if (desktopMode) return
    api
      .getQuota()
      .then((q) => {
        if (q) setQuota(q)
      })
      .catch(() => {})
  }, [desktopMode])

  useEffect(() => {
    refreshQuota()
  }, [refreshQuota, user])

  useEffect(() => {
    if (isCleanMode) {
      setMemory(hasMemory(user?.prefs) ? user.prefs : null)
      if (mode === 'transcript') {
        setMode('live')
        setPhase('start')
        setMessages([])
      }
    } else {
      setMemory(null)
      if (!sessionRef.current && messages.length === 0) {
        setMode('transcript')
        setMessages(transcriptMessages())
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, desktopMode])

  useEffect(() => {
    if (!activeSessionId) return
    if (activeSessionId === sessionRef.current && mode === 'live') return
    let alive = true
    setBusy(true)
    api
      .getSessionMessages(activeSessionId)
      .then((rows) => {
        if (!alive) return
        const { ui, hasResults } = hydrateSessionMessages(rows || [])
        sessionRef.current = activeSessionId
        backendRef.current = 'on'
        slotsRef.current = {}
        setMode('live')
        setPhase(hasResults ? 'results' : 'start')
        setMessages(
          ui.length
            ? ui
            : [{ id: nid(), role: 'system', text: '该会话暂无消息，可继续输入住宿需求。' }],
        )
      })
      .catch(() => {
        if (!alive) return
        setMode('live')
        setMessages([
          { id: nid(), role: 'system', text: '历史会话加载失败，可能已被删除或无权查看。' },
        ])
      })
      .finally(() => {
        if (alive) setBusy(false)
      })
    return () => {
      alive = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeSessionId])

  useEffect(() => {
    const el = logRef.current
    if (!el) return
    if (mode === 'live') {
      el.scrollTop = el.scrollHeight
    } else {
      el.scrollTop = 0
    }
  }, [messages, mode])

  const push = (msg) => setMessages((m) => [...m, { id: nid(), ...msg }])
  const pushBotText = (text) => push({ role: 'bot', kind: 'text', text })

  const resultsMessage = (ranked, relaxed) => ({
    role: 'bot',
    kind: 'results',
    relaxed,
    interactive: true,
    items: ranked.slice(0, 3).map((h) => ({
      hotel: h,
      reason: buildReason(ranked, h),
    })),
  })

  const presentConfirm = (slots, defaultNote) => {
    if (defaultNote) pushBotText(defaultNote)
    pushBotText('收到。先把条件整理成一张确认卡——确认无误再出发，未确认不会开始查询。')
    push({ role: 'bot', kind: 'confirm', rows: slotsToRows(slots) })
    setPhase('confirming')
  }

  const handleUserText = (text) => {
    const parsed = parseText(text)
    const slots = mergeSlots(slotsRef.current, parsed)
    slotsRef.current = slots
    const notes = []

    if (!slots.city) {
      slots.cityTries = (slots.cityTries || 0) + 1
      if (slots.cityTries >= 3) {
        slots.city = '杭州'
        notes.push('目的地一直没有说清，先按「杭州」继续（示例城市之一）。')
      } else {
        pushBotText(
          '先告诉我目的地城市和大致位置？比如「杭州西湖附近」——目前杭州、上海、北京、成都、广州、天津均已接入真实采集数据。',
        )
        return
      }
    }

    if (!slots.dates) {
      slots.dateTries = (slots.dateTries || 0) + 1
      if (slots.dateTries >= 3) {
        slots.dates = '下周三到周五'
        notes.push('日期一直没有说清，先按「下周三到周五」继续。')
      } else {
        pushBotText('大概哪天入住、哪天离店？说「下周三到周五」这样就行。')
        return
      }
    }

    if (phase === 'confirming') {
      pushBotText('条件已更新，重新给你确认卡：')
    }
    presentConfirm(slots, notes.join(' '))
  }

  const askBackend = async (text) => {
    setBusy(true)
    const traceId = nid()
    const streamReplyId = nid()
    let traceShown = false
    let streamReplyShown = false
    const onStep = (step) => {
      setMessages((list) => {
        if (!traceShown) {
          traceShown = true
          return [...list, { id: traceId, role: 'bot', kind: 'trace', steps: [step], live: true }]
        }
        return list.map((m) => (m.id === traceId ? { ...m, steps: [...m.steps, step] } : m))
      })
    }
    const onDelta = (delta) => {
      const piece = delta?.text || ''
      if (!piece && !delta?.reset) return
      setMessages((list) => {
        if (!streamReplyShown) {
          streamReplyShown = true
          return [...list, { id: streamReplyId, role: 'bot', kind: 'text', text: piece }]
        }
        return list.map((m) =>
          m.id === streamReplyId
            ? { ...m, text: delta?.reset ? piece : (m.text || '') + piece }
            : m,
        )
      })
    }
    try {
      const payload = { message: text }
      if (sessionRef.current) payload.session_id = sessionRef.current
      if (desktopMode) {
        payload.client_id = 'desktop-local'
      } else {
        const clientId = getClientId()
        if (clientId) payload.client_id = clientId
      }
      let resp
      try {
        resp = await api.chatStream(payload, onStep, 120000, onDelta)
      } catch (err) {
        if ([400, 401, 403, 404, 429].includes(err?.status)) throw err
        resp = await api.chat(payload)
      }
      backendRef.current = 'on'
      sessionRef.current = resp.session_id
      slotsRef.current = resp.slots || {}
      const nextMemory = hasMemory(resp.memory) ? resp.memory : null
      setMemory(nextMemory)
      if (!desktopMode && user && resp.memory) {
        updateCachedUser({ ...user, prefs: resp.memory })
      }
      if (desktopMode && resp.memory) {
        onPrefsChanged?.(resp.memory)
      }
      if (!desktopMode) {
        refreshQuota()
      }
      onSessionSaved?.(resp.session_id)

      setMessages((list) => {
        const steps = resp.trace || []
        const done = { role: 'bot', kind: 'trace', steps, live: false, mode: resp.mode }
        let next = list
        if (next.some((m) => m.id === traceId)) {
          next = next.map((m) => (m.id === traceId ? { ...m, ...done } : m))
        } else if (steps.length) {
          next = [...next, { id: traceId, ...done }]
        }
        if (next.some((m) => m.id === streamReplyId)) {
          next = next.map((m) => (m.id === streamReplyId ? { ...m, text: resp.reply } : m))
        }
        return next
      })
      if (!streamReplyShown) {
        pushBotText(resp.reply)
      }
      if (resp.card) push({ role: 'bot', kind: 'ask', card: resp.card })
      if (resp.recommendations && resp.recommendations.length) {
        setPhase('results')
        push({
          role: 'bot',
          kind: 'results',
          relaxed: !!resp.relaxed,
          interactive: true,
          items: resp.recommendations.map((h) => ({ hotel: h, reason: h.reason })),
        })
      } else {
        setPhase('start')
        const chips = slotsToChips(resp.slots || {})
        if (chips.length && !resp.card) push({ role: 'bot', kind: 'slots', items: chips })
      }
    } catch (err) {
      setMessages((list) => list.filter((m) => m.id !== traceId && m.id !== streamReplyId))
      if (err?.status === 429 || err?.code === 'QUOTA_EXCEEDED') {
        backendRef.current = 'on'
        setQuota((q) =>
          q
            ? { ...q, remaining: 0, used: q.limit }
            : {
                enabled: true,
                limit: err?.limit || 5,
                used: err?.limit || 5,
                remaining: 0,
              },
        )
        push({
          role: 'bot',
          kind: 'quota',
          text:
            err.message ||
            '今日在线免费体验额度（5 次/天）已用完。欢迎免费下载 Windows 桌面独立版，填入自己的大模型 API Key 即可不限次数使用。',
          downloadUrl: err.downloadUrl || DESKTOP_DOWNLOAD_URL,
        })
        return
      }
      if (err?.status === 400 && (err?.code === 'API_KEY_REQUIRED' || desktopMode)) {
        backendRef.current = 'on'
        pushBotText(
          err.message || '请先点击右上角「API 设置」填写你的大模型 API Key。',
        )
        onRequireApiKey?.()
        return
      }
      if (err?.status === 401 || err?.status === 403) {
        backendRef.current = 'on'
        pushBotText(err.message || '登录状态已失效，请重新登录。')
        return
      }
      backendRef.current = 'off'
      if (desktopMode) {
        pushBotText('本地服务连接断开，请确认桌面程序窗口未关闭。')
      } else {
        handleUserText(text)
      }
    } finally {
      setBusy(false)
    }
  }

  const clearMemory = async () => {
    if (desktopMode) {
      try {
        await api.desktopSavePrefs({})
        setMemory(null)
        onPrefsChanged?.({})
        pushBotText('已清除本机保存的长期偏好。')
      } catch {
        pushBotText('清除失败，请稍后再试。')
      }
      return
    }
    if (getAuthToken()) {
      try {
        const updated = await api.authUpdateMe({ prefs: {} })
        updateCachedUser(updated)
        setMemory(null)
        pushBotText('已清除你账号中保存的长期偏好。')
      } catch {
        pushBotText('清除失败，请稍后再试。')
      }
      return
    }
    const clientId = getClientId()
    if (!clientId) return
    try {
      await api.clearProfile(clientId)
      setMemory(null)
      pushBotText('已清除我记住的你的长期偏好。')
    } catch {
      pushBotText('清除失败，请稍后再试。')
    }
  }

  const send = (raw) => {
    const text = raw.trim()
    if (!text || phase === 'collecting' || busy) return
    const wasTranscript = mode === 'transcript'
    if (wasTranscript) {
      setMode('live')
      setPhase('start')
      slotsRef.current = {}
      weightsRef.current = { ...DEFAULT_WEIGHTS }
      rankedRef.current = []
      sessionRef.current = null
      setMessages([{ id: nid(), role: 'user', text }])
    } else {
      push({ role: 'user', text })
    }

    if (backendRef.current !== 'off') {
      askBackend(text)
      return
    }

    if (!wasTranscript && phase === 'results') {
      if (/便宜|低价|省/.test(text)) return runAdjust('cheap')
      if (/地铁|近一点|位置|近的/.test(text)) return runAdjust('metro')
      if (/换一批|换换|其他|别的/.test(text)) return runAdjust('batch')
      pushBotText(
        '这里可以试这三个调整：下方按钮「便宜一点」「离地铁近」「换一批」；改动日期、人数等条件会重新查询。',
      )
      return
    }
    handleUserText(text)
  }

  const handleSend = () => {
    const text = input.trim()
    if (!text || phase === 'collecting' || busy) return
    setInput('')
    send(text)
  }

  const runCollectAndResults = () => {
    const { ranked, relaxed } = computeRanked(slotsRef.current, weightsRef.current)
    rankedRef.current = ranked
    const pool = slotsRef.current.budget
      ? `预算 ≤ ¥${slotsRef.current.budget}/晚`
      : '不限预算'
    pushBotText(
      `查询完成，${ranked.length} 家候选进入六维评分（${pool}）。给你 Top 3，每家都有得分明细和推荐理由；不满意可以接着说。`,
    )
    push(resultsMessage(ranked, relaxed))
    setPhase('results')
  }

  const runAdjust = (kind) => {
    const slots = slotsRef.current
    if (kind === 'cheap') {
      const base = slots.budget || 380
      slots.budget = Math.max(120, Math.round((base * 0.85) / 10) * 10)
      const { ranked, relaxed } = computeRanked(slots, weightsRef.current)
      rankedRef.current = ranked
      pushBotText(
        `好，预算上限压到 ¥${slots.budget}/晚。调整判定：修改了查询条件，会重新查询；这里直接重排示例结果。${
          relaxed ? ' 满足新预算的候选不足 3 家，已按次优备选补齐。' : ''
        }`,
      )
      push(resultsMessage(ranked, relaxed))
      return
    }
    if (kind === 'metro') {
      weightsRef.current = {
        ...weightsRef.current,
        location: weightsRef.current.location + 15,
        price: Math.max(5, weightsRef.current.price - 5),
      }
      const { ranked } = computeRanked(slots, weightsRef.current)
      rankedRef.current = ranked
      pushBotText(
        '调整判定：仅改权重，本地重新评分——位置权重上调 15，价格权重相应下调，结果即刻刷新。',
      )
      push(resultsMessage(ranked, false))
      return
    }
    if (kind === 'batch') {
      const ranked = rankedRef.current
      if (ranked.length > 3) {
        rankedRef.current = [...ranked.slice(3), ...ranked.slice(0, 3)]
      } else {
        const { ranked: fresh } = computeRanked(slots, weightsRef.current)
        rankedRef.current = [...fresh].reverse()
      }
      pushBotText('换一批：取次优备选，直接轮换清单。')
      push(resultsMessage(rankedRef.current, false))
    }
  }

  const handleAdjust = (kind) => {
    const labels = { cheap: '便宜一点', metro: '要离地铁近的', batch: '换一批' }
    if (backendRef.current === 'on') {
      if (busy) return
      send(labels[kind])
      return
    }
    if (phase !== 'results') return
    push({ role: 'user', text: labels[kind] })
    runAdjust(kind)
  }

  const confirm = () => {
    if (phase !== 'confirming') return
    push({ role: 'user', text: '确认查询' })
    push({ role: 'bot', kind: 'collect', city: slotsRef.current.city })
    setPhase('collecting')
  }

  const editConditions = () => {
    pushBotText('好，直接说想改哪一项——比如「预算改成 300」。')
    setPhase('confirming')
  }

  const reset = (notifyParent = true) => {
    slotsRef.current = {}
    weightsRef.current = { ...DEFAULT_WEIGHTS }
    rankedRef.current = []
    backendRef.current = 'unknown'
    sessionRef.current = null
    setPhase('start')
    setInput('')
    setBusy(false)
    if (isCleanMode) {
      setMode('live')
      setMessages([])
    } else {
      setMode('transcript')
      setMessages(transcriptMessages())
    }
    if (logRef.current) logRef.current.scrollTop = 0
    if (notifyParent) onSessionReset?.()
  }

  useEffect(() => {
    if (resetKey === lastResetKeyRef.current) return
    lastResetKeyRef.current = resetKey
    reset(false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resetKey])

  useEffect(() => {
    if (!externalPrompt || !externalPrompt.text) return
    if (lastExternalIdRef.current === externalPrompt.id) return
    lastExternalIdRef.current = externalPrompt.id
    send(externalPrompt.text)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [externalPrompt])

  return (
    <div className={`screen chat${tall ? ' chat--tall' : ''}`}>
      <div className="screen__head">
        <span className="screen__title">
          <span className="screen__dot" aria-hidden="true" />
          {isCleanMode ? '智能选店对话' : '对话体验工作台'}
        </span>
        <span className="chat__actions-top">
          {!isCleanMode && <span className="tag">实采 / 示例</span>}
          {!desktopMode && quota?.enabled && (
            <span
              className={`tag ${
                quota.remaining === 0 ? 'tag--yellow' : 'tag--green'
              }`}
            >
              今日剩余 {quota.remaining}/{quota.limit} 次
            </span>
          )}
          {memory && (
            <button
              type="button"
              className="chip chat__pill-btn"
              onClick={clearMemory}
              title={`已记住：${memoryText(memory)}`}
            >
              <IconBookmark size={13} /> 已记住偏好 · 清除
            </button>
          )}
          {isCleanMode ? (
            messages.length > 0 && (
              <button
                type="button"
                className="chip chat__pill-btn"
                onClick={() => reset(true)}
              >
                新建对话
              </button>
            )
          ) : (
            <button
              type="button"
              className="chip chat__pill-btn"
              onClick={() => reset(true)}
            >
              重置示例
            </button>
          )}
        </span>
      </div>
      <div className="chat__log" ref={logRef}>
        {isCleanMode && messages.length === 0 && !busy && (
          <div className="chat__empty">
            <span className="chat__empty-icon" aria-hidden="true">
              <IconChat size={22} />
            </span>
            <strong>开始新的选店对话</strong>
            <p className="small">
              直接输入目的地、入住日期与住宿要求，智能体将为你检索候选并完成六维评分。
            </p>
          </div>
        )}
        {messages.map((m) => (
          <Message
            key={m.id}
            msg={m}
            onCollectDone={runCollectAndResults}
            onConfirm={confirm}
            onEdit={editConditions}
            onAdjust={handleAdjust}
            onAsk={(option) => send(option)}
          />
        ))}
        {busy && !messages.some((m) => m.kind === 'trace' && m.live) && (
          <div className="msg">
            <span className="msg__who">AI</span>
            <div className="msg__typing" role="status">
              智能体正在思考…
            </div>
          </div>
        )}
      </div>
      {!isCleanMode && (
        <div className="chat__suggest">
          {SUGGESTIONS.map((s) => (
            <button type="button" key={s} onClick={() => send(s)}>
              试试：{s}
            </button>
          ))}
        </div>
      )}
      <div className="chat__input">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') handleSend()
          }}
          placeholder={
            busy
              ? '正在解析，请稍候…'
              : phase === 'collecting'
                ? '查询中，请稍候…'
                : isCleanMode
                  ? '请输入出行城市、入住日期与住宿需求…'
                  : mode === 'transcript'
                    ? '输入你的需求，开始自己的体验'
                    : '例如：下周三到周五，杭州西湖附近，两个人，预算 400，要含早餐'
          }
          aria-label="输入住宿需求"
          disabled={phase === 'collecting' || busy}
        />
        <button
          type="button"
          className="btn btn--sm"
          onClick={handleSend}
          disabled={phase === 'collecting' || busy}
        >
          发送
        </button>
      </div>
      <div className="chat__foot">
        {isCleanMode
          ? '只做推荐，不涉及预订与支付；价格与库存以第三方平台下单页为准。'
          : '推荐卡按来源标注「携程实采 / 示例数据」；对话由后端实时解析，条件足够后给出六维评分推荐。不涉及预订与支付。'}
      </div>
    </div>
  )
}

function ToolIcon({ tool }) {
  const map = {
    update_conditions: <IconEdit size={14} />,
    search_hotels: <IconSearch size={14} />,
    rank_hotels: <IconScale size={14} />,
    check_constraints: <IconCheck size={14} />,
    check_reply: <IconCheck size={14} />,
    compare_hotels: <IconCompare size={14} />,
    remember_preference: <IconBookmark size={14} />,
    forget_preference: <IconBookmark size={14} />,
    ask_user: <IconChat size={14} />,
    parse: <IconEdit size={14} />,
    adjust: <IconSliders size={14} />,
  }
  return map[tool] || <IconSpark size={14} />
}

function memoryText(m) {
  const parts = []
  if (m.likes_facilities?.length) parts.push(`偏好${m.likes_facilities.join('、')}`)
  if (m.prefer_near_metro) parts.push('喜欢近地铁')
  if (m.typical_budget) parts.push(`常用预算¥${m.typical_budget}`)
  if (m.note) parts.push(m.note)
  return parts.join('；') || '暂无'
}

function AgentTrace({ steps, live, mode }) {
  const tools = steps.filter((s) => s.type === 'tool').length
  return (
    <details className="agent-trace" open={live || undefined}>
      <summary>
        {live ? (
          <span className="agent-trace__live">智能体工作中…</span>
        ) : (
          <span>
            {mode === 'rules' ? '规则模式' : '智能体'}思考过程 · {tools} 步
          </span>
        )}
      </summary>
      <ol className="agent-trace__list">
        {steps.map((s, i) =>
          s.type === 'thought' ? (
            <li key={i} className="agent-trace__thought">
              <IconSpark size={14} />
              <span>{s.text}</span>
            </li>
          ) : s.type === 'notice' ? (
            <li key={i} className="agent-trace__notice">
              <IconAlert size={14} />
              <span>{s.text}</span>
            </li>
          ) : (
            <li key={i} className="agent-trace__step">
              <b>
                <ToolIcon tool={s.tool} />
                {s.label || s.tool}
                {s.auto ? ' · 系统自检' : ''}
              </b>
              <span>{s.summary}</span>
            </li>
          ),
        )}
      </ol>
    </details>
  )
}

function Message({ msg, onCollectDone, onConfirm, onEdit, onAdjust, onAsk }) {
  if (msg.kind === 'trace') {
    return (
      <div className="msg">
        <span className="msg__who">AI</span>
        <AgentTrace steps={msg.steps} live={msg.live} mode={msg.mode} />
      </div>
    )
  }
  if (msg.kind === 'ask') {
    const { card } = msg
    const rows =
      card.kind === 'confirm' && card.conditions ? slotsToRows(card.conditions) : null
    return (
      <div className="msg">
        <span className="msg__who">AI</span>
        <div
          className="confirm-card"
          role="group"
          aria-label={rows ? '条件确认卡' : '智能体提问'}
        >
          <div className="confirm-card__head">
            <span>{rows ? '条件确认卡' : '需要你补充'}</span>
          </div>
          {rows && (
            <dl className="confirm-card__rows">
              {rows.map(([k, v]) => (
                <div className="confirm-card__row" key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
          )}
          {card.options?.length > 0 && (
            <div className="confirm-card__actions">
              {card.options.map((o, i) => (
                <button
                  type="button"
                  key={o}
                  className={i === 0 ? 'btn btn--sm' : 'btn btn--sm btn--ghost'}
                  onClick={() => onAsk(o)}
                >
                  {o}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    )
  }
  if (msg.role === 'system') {
    return (
      <div className="msg msg--system">
        <div className="msg__bubble">{msg.text}</div>
      </div>
    )
  }
  if (msg.role === 'user') {
    return (
      <div className="msg msg--user">
        <span className="msg__who">你</span>
        <div className="msg__bubble">{msg.text}</div>
      </div>
    )
  }
  if (msg.kind === 'quota') {
    return (
      <div className="msg">
        <span className="msg__who">AI</span>
        <div
          className="confirm-card"
          role="group"
          aria-label="今日在线体验额度已用完"
        >
          <div className="confirm-card__head">
            <span>今日在线体验额度已用完</span>
            <span className="tag tag--yellow">每日 5 次</span>
          </div>
          <p
            style={{
              padding: '12px 14px 4px',
              fontSize: 'var(--fs-14)',
              lineHeight: 1.65,
            }}
          >
            {msg.text}
          </p>
          <div className="confirm-card__actions">
            <a href={msg.downloadUrl} download className="btn btn--sm">
              <IconDownload size={14} />
              免费下载 Windows 桌面版
            </a>
          </div>
        </div>
      </div>
    )
  }
  if (msg.kind === 'confirm') {
    return (
      <div className="msg">
        <span className="msg__who">AI</span>
        <div className="confirm-card" role="group" aria-label="条件确认卡">
          <div className="confirm-card__head">
            <span>条件确认卡</span>
            {msg.completed ? (
              <span className="tag tag--green">已确认</span>
            ) : null}
          </div>
          <dl className="confirm-card__rows">
            {msg.rows.map(([k, v]) => (
              <div className="confirm-card__row" key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          {!msg.completed && (
            <div className="confirm-card__actions">
              <button type="button" className="btn btn--sm" onClick={onConfirm}>
                确认查询
              </button>
              <button
                type="button"
                className="btn btn--sm btn--ghost"
                onClick={onEdit}
              >
                修改条件
              </button>
            </div>
          )}
        </div>
      </div>
    )
  }
  if (msg.kind === 'collect') {
    return (
      <div className="msg">
        <span className="msg__who">AI</span>
        <CollectFlow
          city={msg.city}
          completed={!!msg.completed}
          onDone={onCollectDone}
        />
      </div>
    )
  }
  if (msg.kind === 'slots') {
    return (
      <div className="msg">
        <span className="msg__who">AI</span>
        <div className="slot-row" aria-label="已识别的条件">
          {msg.items.map(([k, v]) => (
            <span className="slot-chip" key={k}>
              <b>{k}</b>
              {v}
            </span>
          ))}
        </div>
      </div>
    )
  }
  if (msg.kind === 'results') {
    return (
      <div className="msg">
        <span className="msg__who">AI</span>
        <div className="rec-list">
          {msg.relaxed && (
            <p className="small">
              满足原始预算的候选不足，已按次优备选补齐。
            </p>
          )}
          {msg.items.map((item, i) => (
            <RecommendCard
              key={item.hotel.id}
              hotel={item.hotel}
              rank={i + 1}
              reason={item.reason}
            />
          ))}
          {msg.interactive && (
            <div className="rec-adjust-bar">
              <button
                type="button"
                className="chip"
                onClick={() => onAdjust('cheap')}
              >
                便宜一点
              </button>
              <button
                type="button"
                className="chip"
                onClick={() => onAdjust('metro')}
              >
                离地铁近
              </button>
              <button
                type="button"
                className="chip"
                onClick={() => onAdjust('batch')}
              >
                换一批
              </button>
            </div>
          )}
        </div>
      </div>
    )
  }
  return (
    <div className="msg">
      <span className="msg__who">AI</span>
      <div className="msg__bubble">{msg.text}</div>
    </div>
  )
}
