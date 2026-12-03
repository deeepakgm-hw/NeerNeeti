import { createContext, useContext, useState, type ReactNode } from 'react'
import en from './en.json'
import kn from './kn.json'

export type Lang = 'en' | 'kn'
type Dict = typeof en

interface I18nContextValue {
  lang: Lang
  setLang: (lang: Lang) => void
  toggleLang: () => void
  t: Dict
}

const I18nContext = createContext<I18nContextValue | null>(null)

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>('en')
  const toggleLang = () => setLang((prev) => (prev === 'en' ? 'kn' : 'en'))
  const t = lang === 'en' ? en : (kn as unknown as Dict)

  return (
    <I18nContext.Provider value={{ lang, setLang, toggleLang, t }}>
      {children}
    </I18nContext.Provider>
  )
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n must be used inside LanguageProvider')
  return ctx
}
