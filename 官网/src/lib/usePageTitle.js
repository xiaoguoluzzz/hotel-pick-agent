import { useEffect } from 'react'

export function usePageTitle(title) {
  useEffect(() => {
    document.title = title
      ? `${title}｜酒店优选智能体`
      : '酒店优选智能体｜一句话，选对酒店'
  }, [title])
}
