// 首页五站列表右侧的微缩产品界面示意图（每站对应真实功能模块）
export default function StationPreview({ id }) {
  if (id === 'say') {
    return (
      <div className="station-row__preview" aria-hidden="true">
        <div className="mini-ui__row">
          <b>条件确认卡</b>
          <span className="mini-ui__chip mini-ui__chip--on">待确认</span>
        </div>
        <div className="mini-ui__chips">
          <span className="mini-ui__chip">杭州 · 西湖</span>
          <span className="mini-ui__chip">≤¥400</span>
          <span className="mini-ui__chip">含早餐</span>
        </div>
      </div>
    )
  }

  if (id === 'collect') {
    return (
      <div className="station-row__preview" aria-hidden="true">
        <div className="mini-ui__row">
          <b>公开信息检索</b>
          <span className="num" style={{ color: 'var(--green)' }}>
            39/42
          </span>
        </div>
        <div className="mini-ui__bar">
          <span style={{ width: '82%' }} />
        </div>
        <div className="mini-ui__row">
          <span>去重剔除 3 家</span>
          <span>重试 1</span>
        </div>
      </div>
    )
  }

  if (id === 'score') {
    return (
      <div className="station-row__preview" aria-hidden="true">
        <div className="mini-ui__row">
          <span>价格 / 评分 / 位置</span>
          <b className="num" style={{ color: 'var(--green)' }}>
            79.3
          </b>
        </div>
        <div className="mini-ui__bar">
          <span style={{ width: '86%' }} />
        </div>
        <div className="mini-ui__bar">
          <span style={{ width: '74%', opacity: 0.72 }} />
        </div>
        <div className="mini-ui__bar">
          <span style={{ width: '92%', opacity: 0.55 }} />
        </div>
      </div>
    )
  }

  if (id === 'adjust') {
    return (
      <div className="station-row__preview" aria-hidden="true">
        <div className="mini-ui__row">
          <b>口语调权</b>
          <span>当场重排</span>
        </div>
        <div className="mini-ui__chips">
          <span className="mini-ui__chip mini-ui__chip--on">离地铁近</span>
          <span className="mini-ui__chip">便宜一点</span>
          <span className="mini-ui__chip">换一批</span>
        </div>
      </div>
    )
  }

  return (
    <div className="station-row__preview" aria-hidden="true">
      <div className="mini-ui__row">
        <b>含早餐 · 自动沉淀</b>
        <span className="mini-ui__toggle" />
      </div>
      <div className="mini-ui__row">
        <span>地铁 500 m 内</span>
        <span className="mini-ui__toggle" />
      </div>
      <div className="mini-ui__row">
        <span>高楼层</span>
        <span className="mini-ui__toggle mini-ui__toggle--off" />
      </div>
    </div>
  )
}
