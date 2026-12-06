import { useEffect, useRef, useState } from 'react'
import { Bot, Droplets, Leaf, Mic, Send, Sparkles, Volume2, X, Zap } from 'lucide-react'
import type { AlertItem, Infrastructure, Zone } from './data'
import { useLocalization } from './i18n'

type ChatMessage = { id: number; role: 'assistant' | 'user'; text: string }
type RecognitionResultEvent = { results: ArrayLike<ArrayLike<{ transcript: string }>> }
type RecognitionErrorEvent = { error: string }
type SpeechRecognitionLike = {
  lang: string
  interimResults: boolean
  maxAlternatives: number
  onresult: ((event: RecognitionResultEvent) => void) | null
  onerror: ((event: RecognitionErrorEvent) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}
type SpeechRecognitionConstructor = new () => SpeechRecognitionLike

declare global {
  interface Window {
    SpeechRecognition?: SpeechRecognitionConstructor
    webkitSpeechRecognition?: SpeechRecognitionConstructor
  }
}

type ChatbotProps = {
  water: number
  supply: number
  energy: number
  renewable: number
  intensity: number
  lossPercent: number
  emissions: number
  forecast: { value: number; kind: string; unit: string }
  dataMode: 'simulation' | 'connected'
  zones: Zone[]
  alerts: AlertItem[]
  infrastructure: Infrastructure[]
}

const suggestions = [
  'Summarize network performance',
  'Any critical alerts?',
  'Which zone has the highest water loss?',
]

function answerQuestion(question: string, context: ChatbotProps): string {
  const query = question.toLowerCase()
  const dataLabel = context.dataMode === 'connected' ? 'Connected readings' : 'Demonstration data'

  if (/^(hi|hello|hey|good morning|good afternoon)\b/.test(query) || /வணக்கம்|ನಮಸ್ಕಾರ|नमस्ते/.test(query)) {
    return 'Hello! I can help you explore water and energy performance, zone losses, forecasts, alerts, and infrastructure in this workspace.'
  }

  if (/alert|critical|warning|issue|problem|எச்சரிக்கை|அலர்ட்|ಎಚ್ಚರಿಕೆ|ಅಲರ್ಟ್|चेतावनी|अलर्ट/.test(query)) {
    const activeAlerts = context.alerts.filter((alert) => !alert.read)
    if (!activeAlerts.length) return 'There are no unread alerts in the current workspace.'
    const critical = activeAlerts.filter((alert) => alert.severity === 'critical')
    const alertLines = activeAlerts.slice(0, 3).map((alert) => `${alert.severity.toUpperCase()}: ${alert.title} (${alert.zone})`)
    return `${critical.length ? `${critical.length} critical alert${critical.length === 1 ? '' : 's'} need attention. ` : ''}${activeAlerts.length} unread alert${activeAlerts.length === 1 ? '' : 's'}:\n${alertLines.join('\n')}`
  }

  if (/forecast|tomorrow|predict|upcoming|முன்னறிவிப்பு|முன்கணிப்பு|ಮುನ್ಸೂಚನೆ|पूर्वानुमान|अनुमान/.test(query)) {
    return `The current ${context.forecast.kind.toLowerCase()} baseline forecast is ${context.forecast.value.toFixed(1)} ${context.forecast.unit} for the next forecast day. This is a rolling-mean and trend estimate, not an ML prediction.`
  }

  const matchedZone = context.zones.find((zone) => zone.name !== 'All zones' && query.includes(zone.name.toLowerCase()))
  if (matchedZone) {
    return `${matchedZone.name} is showing ${matchedZone.demand} ML/day demand, ${matchedZone.supply} ML/day supply, and ${matchedZone.loss.toFixed(1)}% estimated water loss. Network energy intensity for this zone is ${matchedZone.intensity} kWh/ML.`
  }

  if (/water|loss|leak|supply|consumption|demand|நீர்|தண்ணீர்|கசிவு|நுகர்வு|தேவை|ನೀರು|ಸೋರಿಕೆ|ಬೇಡಿಕೆ|पानी|जल|रिसाव|खपत|मांग/.test(query)) {
    const highestLoss = [...context.zones].filter((zone) => zone.name !== 'All zones').sort((a, b) => b.loss - a.loss)[0]
    return `${dataLabel}: water demand is ${context.water.toFixed(1)} ML/day and supply is ${context.supply.toFixed(1)} ML/day, with estimated network loss of ${context.lossPercent.toFixed(1)}%. ${highestLoss.name} has the highest zone loss (${highestLoss.loss.toFixed(1)}%).`
  }

  if (/energy|power|electric|renewable|solar|carbon|emission|ஆற்றல்|மின்சாரம்|சூரிய|கார்பன்|ಶಕ್ತಿ|ವಿದ್ಯುತ್|ಸೌರ|ಇಂಗಾಲ|ऊर्जा|बिजली|सौर|कार्बन/.test(query)) {
    const renewableShare = context.energy > 0 ? context.renewable / context.energy * 100 : 0
    return `${dataLabel}: energy use is ${context.energy.toFixed(1)} MWh/day, including ${context.renewable.toFixed(1)} MWh/day renewable generation (${renewableShare.toFixed(1)}%). Energy intensity is ${context.intensity.toFixed(0)} kWh/ML and estimated emissions are ${context.emissions.toFixed(1)} tCO2/day.`
  }

  if (/optim|schedule|pump|save|saving|cost|tariff|மேம்படுத்த|அட்டவணை|பம்ப்|சேமிப்பு|செலவு|ಉತ್ಕೃಷ್ಟೀಕರ|ವೇಳಾಪಟ್ಟಿ|ಪಂಪ್|ಉಳಿತಾಯ|ವೆಚ್ಚ|अनुकूलन|अनुसूची|पंप|बचत|लागत/.test(query)) {
    return 'Open Optimisation engine to calculate a feasible pump schedule. It balances energy, cost, water, and carbon objectives while checking supply, pump capacity, and reservoir reserves. Results are modelled estimates and should be validated before operational use.'
  }

  const namedAsset = context.infrastructure.find((asset) =>
    query.includes(asset.name.toLowerCase()) || query.includes(asset.id.toLowerCase()),
  )
  if (namedAsset) {
    return `${namedAsset.name} (${namedAsset.id}) is ${namedAsset.status.toLowerCase()} in ${namedAsset.zone}. It reports ${namedAsset.throughput} ML/day throughput, ${namedAsset.energy.toFixed(1)} MWh/day energy use, and ${namedAsset.alerts} open alert${namedAsset.alerts === 1 ? '' : 's'}.`
  }

  if (/asset|pump|station|reservoir|plant|maintenance|infrastructure|கட்டமைப்பு|நீர்த்தேக்கம்|பராமரிப்பு|ಮೂಲಸೌಕರ್ಯ|ಜಲಾಶಯ|ನಿರ್ವಹಣೆ|बुनियादी ढाँचा|जलाशय|रखरखाव/.test(query)) {
    const maintenance = context.infrastructure.filter((asset) => asset.status === 'Maintenance')
    return `${context.infrastructure.length} infrastructure assets are listed. ${maintenance.length ? `${maintenance.map((asset) => `${asset.name} (${asset.id})`).join(', ')} is currently marked for maintenance.` : 'No assets are currently marked for maintenance.'} Open Infrastructure map to inspect assets.`
  }

  if (/summar|overview|status|performance|network|சுருக்கம்|நிலை|செயல்திறன்|வலையமைப்பு|ಸಾರಾಂಶ|ಸ್ಥಿತಿ|ಕಾರ್ಯಕ್ಷಮತೆ|ಜಾಲ|सारांश|स्थिति|प्रदर्शन|नेटवर्क/.test(query)) {
    return `${dataLabel} summary: water demand ${context.water.toFixed(1)} ML/day, energy use ${context.energy.toFixed(1)} MWh/day, estimated water loss ${context.lossPercent.toFixed(1)}%, renewable generation ${context.renewable.toFixed(1)} MWh/day, and ${context.alerts.filter((alert) => !alert.read).length} unread alert${context.alerts.filter((alert) => !alert.read).length === 1 ? '' : 's'}.`
  }

  return 'I can answer questions about current water and energy metrics, zone losses, forecasts, alerts, or infrastructure. Try one of the suggested questions below. I only use data already available in this dashboard.'
}

export default function Chatbot(props: ChatbotProps) {
  const { locale, t } = useLocalization()
  const [isOpen, setIsOpen] = useState(false)
  const [input, setInput] = useState('')
  const [isListening, setIsListening] = useState(false)
  const [voiceStatus, setVoiceStatus] = useState('')
  const [speakingMessageId, setSpeakingMessageId] = useState<number | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([
    { id: 0, role: 'assistant', text: 'Hi! I’m your NEXUS assistant. Ask me about network performance, alerts, zones, forecasts, or infrastructure.' },
  ])
  const nextId = useRef(1)
  const endOfMessages = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null)
  const activeSpeechRef = useRef<number | null>(null)
  const speechLocale = { en: 'en-US', ta: 'ta-IN', kn: 'kn-IN', hi: 'hi-IN' }[locale]

  useEffect(() => () => {
    const recognition = recognitionRef.current
    recognitionRef.current = null
    if (recognition) {
      recognition.onresult = null
      recognition.onerror = null
      recognition.onend = null
      recognition.stop()
    }
    activeSpeechRef.current = null
    window.speechSynthesis?.cancel()
  }, [])

  useEffect(() => {
    endOfMessages.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [messages, isOpen])

  useEffect(() => {
    if (isOpen) inputRef.current?.focus()
  }, [isOpen])

  const sendMessage = (text: string) => {
    const question = text.trim()
    if (!question) return
    setMessages((current) => [
      ...current,
      { id: nextId.current++, role: 'user', text: question },
      { id: nextId.current++, role: 'assistant', text: answerQuestion(question, props) },
    ])
    setInput('')
    setVoiceStatus('')
  }

  const closeChat = () => {
    recognitionRef.current?.stop()
    activeSpeechRef.current = null
    window.speechSynthesis?.cancel()
    setSpeakingMessageId(null)
    setIsOpen(false)
  }

  const toggleListening = () => {
    if (isListening) {
      recognitionRef.current?.stop()
      return
    }

    const Recognition = window.SpeechRecognition ?? window.webkitSpeechRecognition
    if (!Recognition) {
      setVoiceStatus(t('Voice input is not supported in this browser.'))
      return
    }

    const recognition = new Recognition()
    recognition.lang = speechLocale
    recognition.interimResults = false
    recognition.maxAlternatives = 1
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript.trim()
      if (transcript) {
        setInput(transcript)
        sendMessage(transcript)
      } else {
        setVoiceStatus(t('No speech detected. Please try again.'))
      }
    }
    recognition.onerror = (event) => {
      const message = event.error === 'not-allowed' || event.error === 'service-not-allowed'
        ? 'Microphone access was denied. Allow microphone access and try again.'
        : event.error === 'no-speech'
          ? 'No speech detected. Please try again.'
          : 'Voice input failed. Please try again.'
      setVoiceStatus(t(message))
    }
    recognition.onend = () => {
      recognitionRef.current = null
      setIsListening(false)
    }

    recognitionRef.current = recognition
    setVoiceStatus('')
    try {
      recognition.start()
      setIsListening(true)
    } catch (error) {
      recognitionRef.current = null
      setVoiceStatus(t('Voice input failed. Please try again.'))
      console.error('Unable to start voice input.', error)
    }
  }

  const speakMessage = (message: ChatMessage) => {
    if (!window.speechSynthesis) {
      setVoiceStatus(t('Spoken replies are not supported in this browser.'))
      return
    }

    if (speakingMessageId === message.id) {
      activeSpeechRef.current = null
      window.speechSynthesis.cancel()
      setSpeakingMessageId(null)
      return
    }

    activeSpeechRef.current = null
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(message.text)
    utterance.lang = 'en-US'
    utterance.onend = () => {
      if (activeSpeechRef.current !== message.id) return
      activeSpeechRef.current = null
      setSpeakingMessageId(null)
    }
    utterance.onerror = () => {
      if (activeSpeechRef.current !== message.id) return
      activeSpeechRef.current = null
      setSpeakingMessageId(null)
      setVoiceStatus(t('Spoken reply failed. Please try again.'))
    }
    setVoiceStatus('')
    activeSpeechRef.current = message.id
    setSpeakingMessageId(message.id)
    window.speechSynthesis.speak(utterance)
  }

  return (
    <div className="nexus-chat">
      {isOpen && (
        <section className="nexus-chat-panel" aria-label={t('NEXUS assistant')}>
          <header className="nexus-chat-header">
            <div className="nexus-chat-avatar"><Bot size={19} /></div>
            <div className="nexus-chat-title">
              <strong>{t('NEXUS assistant')}</strong>
              <span><i /> {t('Dashboard data · on-device')}</span>
            </div>
            <button type="button" className="nexus-chat-close" aria-label={t('Close chat')} onClick={closeChat}><X size={18} /></button>
          </header>
          <div className="nexus-chat-messages" role="log" aria-live="polite" aria-relevant="additions">
            {messages.map((message) => (
              <div className={`nexus-chat-message ${message.role}`} key={message.id}>
                {message.role === 'assistant' && <span className="nexus-chat-message-icon"><Sparkles size={13} /></span>}
                <p>{message.text}</p>
                {message.role === 'assistant' && <button type="button" className={`nexus-chat-speak ${speakingMessageId === message.id ? 'is-speaking' : ''}`} aria-label={t(speakingMessageId === message.id ? 'Stop spoken reply' : 'Speak reply')} title={t(speakingMessageId === message.id ? 'Stop spoken reply' : 'Speak reply')} onClick={() => speakMessage(message)}>{speakingMessageId === message.id ? <X size={13} /> : <Volume2 size={13} />}</button>}
              </div>
            ))}
            {messages.length === 1 && (
              <div className="nexus-chat-suggestions">
                <span>{t('TRY ASKING')}</span>
                {suggestions.map((suggestion, index) => {
                  const Icon = [Zap, Droplets, Leaf][index]
                  return <button type="button" key={suggestion} onClick={() => sendMessage(suggestion)}><Icon size={13} />{t(suggestion)}</button>
                })}
              </div>
            )}
            <div ref={endOfMessages} />
          </div>
          <form className="nexus-chat-form" onSubmit={(event) => { event.preventDefault(); sendMessage(input) }}>
            <input ref={inputRef} value={input} onChange={(event) => setInput(event.target.value)} placeholder={t('Ask about your network...')} aria-label={t('Message the NEXUS assistant')} />
            <button type="button" className={`nexus-chat-voice ${isListening ? 'is-listening' : ''}`} aria-label={t(isListening ? 'Stop listening' : 'Start voice input')} title={t(isListening ? 'Stop listening' : 'Start voice input')} aria-pressed={isListening} onClick={toggleListening}><Mic size={16} /></button>
            <button type="submit" disabled={!input.trim()} aria-label={t('Send message')}><Send size={16} /></button>
          </form>
          {voiceStatus && <div className="nexus-chat-voice-status" role="status">{voiceStatus}</div>}
          <div className="nexus-chat-disclaimer">{t('Answers use current dashboard data and may be estimates.')} {t('Voice input uses your selected language and your browser speech service; spoken replies are in English.')}</div>
        </section>
      )}
      <button
        type="button"
        className={`nexus-chat-launcher ${isOpen ? 'is-open' : ''}`}
        aria-label={t(isOpen ? 'Close NEXUS assistant' : 'Open NEXUS assistant')}
        aria-expanded={isOpen}
        onClick={() => { if (isOpen) closeChat(); else setIsOpen(true) }}
      >
        {isOpen ? <X size={21} /> : <><Sparkles size={17} /><span>{t('Ask NEXUS')}</span></>}
      </button>
    </div>
  )
}
