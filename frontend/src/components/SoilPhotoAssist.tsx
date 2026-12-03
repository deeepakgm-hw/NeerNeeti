
import { useState, useRef, useCallback } from 'react'
import { useI18n } from '../i18n'
import {
  calibrateSoilPhoto,
  analyzeSoilPhoto,
  confirmSoilPhoto,
  getSoilPhotoStatus,
  type SoilPhotoAnalyzeResponse,
} from '../api/client'

interface SoilPhotoAssistProps {
  plotId: string
  onPlanDataChanged: () => Promise<void>
}

export function SoilPhotoAssist({ plotId, onPlanDataChanged }: SoilPhotoAssistProps) {
  const { lang, t } = useI18n()
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [status, setStatus] = useState<{ calibrated: boolean } | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [result, setResult] = useState<SoilPhotoAnalyzeResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [calibratingKind, setCalibratingKind] = useState<'dry' | 'wet' | null>(null)

  const fetchStatus = useCallback(async () => {
    try {
      const s = await getSoilPhotoStatus(plotId)
      setStatus(s)
    } catch (e) {
      console.error('Failed to fetch photo status', e)
    }
  }, [plotId])

  // Fetch status on mount
  useState(() => {
    fetchStatus()
  })

  const resizeImage = (file: File): Promise<Blob> => {
    return new Promise((resolve) => {
      const reader = new FileReader()
      reader.onload = (e) => {
        const img = new Image()
        img.onload = () => {
          const canvas = document.createElement('canvas')
          const maxDim = 1024
          let w = img.width
          let h = img.height
          if (w > maxDim || h > maxDim) {
            if (w > h) {
              h = Math.round((h * maxDim) / w)
              w = maxDim
            } else {
              w = Math.round((w * maxDim) / h)
              h = maxDim
            }
          }
          canvas.width = w
          canvas.height = h
          const ctx = canvas.getContext('2d')!
          ctx.drawImage(img, 0, 0, w, h)
          canvas.toBlob((blob) => resolve(blob!), 'image/jpeg', 0.85)
        }
        img.src = e.target?.result as string
      }
      reader.readAsDataURL(file)
    })
  }

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    setError(null)
    setResult(null)

    try {
      const resizedBlob = await resizeImage(file)
      const resizedFile = new File([resizedBlob], file.name, { type: 'image/jpeg' })

      if (calibratingKind) {
        // Calibration mode
        setAnalyzing(true)
        await calibrateSoilPhoto(plotId, calibratingKind, resizedFile)
        setCalibratingKind(null)
        await fetchStatus()
      } else {
        // Analyze mode
        setAnalyzing(true)
        const res = await analyzeSoilPhoto(plotId, resizedFile)
        setResult(res)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error')
    } finally {
      setAnalyzing(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  const handleConfirm = async (confirmedClass: 'crumbles' | 'loose_ball' | 'sticky') => {
    if (!result?.photo_id) return
    setAnalyzing(true)
    setError(null)
    try {
      await confirmSoilPhoto(result.photo_id, confirmedClass)
      await onPlanDataChanged()
      setResult(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error')
    } finally {
      setAnalyzing(false)
    }
  }

  const isCalibrated = status?.calibrated ?? false

  return (
    <div className="mt-6 rounded-card border border-line bg-cardbg p-4">
      <h2 className="font-display text-lg font-bold text-ink">{t.field.photoAssistTitle}</h2>
      <p className="mt-1 text-xs text-muted">{t.field.photoAssistSubtitle}</p>

      <div className="mt-4 flex flex-col gap-3">
        {!isCalibrated ? (
          <div className="rounded-2xl border border-turmeric bg-turmeric/10 p-4">
            <p className="text-sm font-semibold text-ink">{t.field.calibrationNeeded}</p>
            <div className="mt-3 flex gap-2">
              <button
                type="button"
                onClick={() => setCalibratingKind('dry')}
                className="min-h-[44px] flex-1 rounded-pill bg-white px-4 text-sm font-semibold text-ink shadow-sm"
              >
                {t.field.calibrateDry}
              </button>
              <button
                type="button"
                onClick={() => setCalibratingKind('wet')}
                className="min-h-[44px] flex-1 rounded-pill bg-white px-4 text-sm font-semibold text-ink shadow-sm"
              >
                {t.field.calibrateWet}
              </button>
            </div>
          </div>
        ) : (
          <>
            <input
              type="file"
              accept="image/*"
              capture="environment"
              ref={fileInputRef}
              onChange={handleFileChange}
              className="hidden"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={analyzing}
              className="min-h-[48px] w-full rounded-pill bg-forest px-6 text-base font-semibold text-offwhite transition hover:opacity-95 disabled:opacity-60"
            >
              {analyzing ? t.common.loading : t.field.takePhoto}
            </button>

            {error && <p className="text-sm font-semibold text-clayred">{error}</p>}

            {result && (
              <div className="mt-4 rounded-2xl border border-line bg-white p-4">
                {!result.quality.ok ? (
                  <div className="text-clayred">
                    <p className="font-bold">{t.field.qualityFailed}</p>
                    <ul className="mt-2 text-sm">
                      {result.quality.messages_en.map((m, i) => (
                        <li key={i}>{lang === 'en' ? m : result.quality.messages_kn[i]}</li>
                      ))}
                    </ul>
                  </div>
                ) : (
                  <>
                    <p className="text-sm text-muted">{t.field.photoHint}</p>
                    <div className="mt-3 flex justify-between text-sm">
                      <span>{t.field.suggestedState}:</span>
                      <span className="font-bold">{result.class}</span>
                    </div>
                    <div className="flex justify-between text-sm">
                      <span>{t.field.confidence}:</span>
                      <span className="font-bold">{result.confidence}</span>
                    </div>

                    <div className="mt-4 flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleConfirm(result.class!)}
                        className="min-h-[44px] flex-1 rounded-pill bg-tealwater px-4 text-sm font-semibold text-white"
                      >
                        {t.field.accept}
                      </button>
                      <div className="flex flex-1 gap-1">
                        {(['crumbles', 'loose_ball', 'sticky'] as const).map((c) => (
                          <button
                            key={c}
                            type="button"
                            onClick={() => handleConfirm(c)}
                            className="min-h-[44px] flex-1 rounded-pill bg-white px-2 text-xs font-semibold text-ink shadow-sm"
                          >
                            {t.field.choices[c].title}
                          </button>
                        ))}
                      </div>
                    </div>
                  </>
                )}
              </div>
            )}
          </>
        )}

        {calibratingKind && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
            <div className="w-full max-w-sm rounded-card bg-white p-6 shadow-lg">
              <h3 className="font-display text-xl font-bold">
                {t.field.calibrating}: {calibratingKind}
              </h3>
              <p className="mt-2 text-sm text-muted">{t.field.calibrationTips}</p>
              <input
                type="file"
                accept="image/*"
                capture="environment"
                ref={fileInputRef}
                onChange={handleFileChange}
                className="mt-4 block w-full text-sm text-ink"
              />
              <button
                type="button"
                onClick={() => setCalibratingKind(null)}
                className="mt-4 min-h-[44px] w-full rounded-pill bg-cardbg px-4 text-sm font-semibold text-ink"
              >
                {t.common.cancel}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
