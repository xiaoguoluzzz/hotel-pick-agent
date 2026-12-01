// 六维评分工具：相对折算 + 加权求和（数据为示例）
export const DIMENSIONS = [
  {
    key: 'price',
    name: '价格竞争力',
    short: '价格',
    desc: '与同批候选的价格带比较，越低于均价、越贴近预算上限优势越大。',
  },
  {
    key: 'rating',
    name: '综合评分',
    short: '评分',
    desc: '平台公开评分的相对位置，结合点评数量做参考，不迷信单一高分。',
  },
  {
    key: 'location',
    name: '位置便利',
    short: '位置',
    desc: '按与地铁、商圈、地标的距离折算，通勤与出行成本纳入考量。',
  },
  {
    key: 'facility',
    name: '设施匹配',
    short: '设施',
    desc: '对照本次条件中的设施要求（如含早、泳池、停车）计算覆盖程度。',
  },
  {
    key: 'sentiment',
    name: '点评情感',
    short: '情感',
    desc: '对点评文本做情感分析，量化为 0–100 的正负面倾向指标。',
  },
  {
    key: 'pref',
    name: '偏好匹配',
    short: '偏好',
    desc: '与沉淀的个人偏好（如近地铁、含早餐、高楼层）的一致程度。',
  },
]

export const DEFAULT_WEIGHTS = {
  price: 25,
  rating: 20,
  location: 20,
  facility: 10,
  sentiment: 15,
  pref: 10,
}

export const DIM_COLORS = {
  price: '#D9A306',
  rating: '#0E6B52',
  location: '#1F5FA8',
  facility: '#2E8B6E',
  sentiment: '#334155',
  pref: '#6B8F7E',
}

export const WEIGHT_PRESETS = [
  { id: 'default', name: '默认权重', weights: { ...DEFAULT_WEIGHTS } },
  {
    id: 'save',
    name: '省钱优先',
    weights: { price: 45, rating: 12, location: 13, facility: 8, sentiment: 12, pref: 10 },
  },
  {
    id: 'quality',
    name: '品质优先',
    weights: { price: 10, rating: 28, location: 18, facility: 12, sentiment: 20, pref: 12 },
  },
  {
    id: 'commute',
    name: '通勤省心',
    weights: { price: 15, rating: 18, location: 38, facility: 8, sentiment: 11, pref: 10 },
  },
]

function mmNorm(values, lowerIsBetter = false) {
  const min = Math.min(...values)
  const max = Math.max(...values)
  return values.map((v) => {
    if (max === min) return 100
    const ratio = (v - min) / (max - min)
    return Math.round((lowerIsBetter ? 1 - ratio : ratio) * 100)
  })
}

// 对一组候选酒店做 min-max 归一化，返回带 dims（0–100）的新数组
export function normalizeHotels(hotels) {
  const price = mmNorm(hotels.map((h) => h.price), true)
  const rating = mmNorm(hotels.map((h) => h.rating), false)
  const location = mmNorm(hotels.map((h) => h.distMetro), true)
  return hotels.map((h, i) => ({
    ...h,
    dims: {
      price: price[i],
      rating: rating[i],
      location: location[i],
      facility: h.facilityFit,
      sentiment: h.sentiment,
      pref: h.prefMatch,
    },
  }))
}

export function scoreHotels(hotels, weights) {
  const dimsList = normalizeHotels(hotels)
  let effective = weights
  let wSum = DIMENSIONS.reduce((acc, d) => acc + (weights[d.key] || 0), 0)
  if (wSum <= 0) {
    effective = Object.fromEntries(DIMENSIONS.map((d) => [d.key, 1]))
    wSum = DIMENSIONS.length
  }
  return dimsList
    .map((h) => {
      const score =
        DIMENSIONS.reduce(
          (acc, d) => acc + (h.dims[d.key] || 0) * (effective[d.key] || 0),
          0,
        ) / wSum
      return { ...h, score: Math.round(score * 10) / 10 }
    })
    .sort((a, b) => b.score - a.score)
}

// 推荐理由：引用得分优势与条件匹配点
const REASON_BY_DIM = {
  price: (h, ctx) =>
    `价格竞争力突出，比同批候选均价低约 ${ctx.priceGap}%`,
  rating: (h) => `平台评分 ${h.rating.toFixed(1)}，累计点评 ${h.reviewCount} 条`,
  location: (h) => `距地铁约 ${h.distMetro} 米，位置便利`,
  facility: (h) => `设施匹配 ${h.facilityFit} 分，本次所需设施覆盖度高`,
  sentiment: (h) => `点评情感 ${h.sentiment} 分，口碑整体正面`,
  pref: (h) => `与你沉淀的偏好匹配度 ${h.prefMatch} 分`,
}

export function buildReason(rankedList, hotel) {
  const avg =
    rankedList.reduce((acc, h) => acc + h.price, 0) / rankedList.length
  const ctx = {
    priceGap: Math.max(0, Math.round((1 - hotel.price / avg) * 100)),
  }
  const top = DIMENSIONS.map((d) => ({ key: d.key, v: hotel.dims[d.key] }))
    .sort((a, b) => b.v - a.v)
    .slice(0, 2)
  return top.map((t) => REASON_BY_DIM[t.key](hotel, ctx)).join('；') + '。'
}
