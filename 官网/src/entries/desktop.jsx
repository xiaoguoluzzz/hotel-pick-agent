import ReactDOM from 'react-dom/client'
import '@fontsource-variable/noto-sans-sc'
import '@fontsource/barlow-condensed/latin-500.css'
import '@fontsource/barlow-condensed/latin-600.css'
import '@fontsource/barlow-condensed/latin-700.css'
import '../styles/global.css'
import DesktopApp from '../pages/DesktopApp.jsx'

ReactDOM.createRoot(document.getElementById('root')).render(<DesktopApp />)
