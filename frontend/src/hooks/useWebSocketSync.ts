import { useEffect, useRef, useState } from 'react'

export type WsStatus = 'live' | 'reconnecting' | 'offline'

export interface RealtimeEvent {
  event_id: string
  event_type: string
  entity_id: string
  timestamp: string
  version: number
  payload: Record<string, unknown>
}

export function useWebSocketSync(onEvent: (evt: RealtimeEvent) => void): {
  wsStatus: WsStatus
  lastVersion: number
} {
  const [wsStatus, setWsStatus] = useState<WsStatus>('reconnecting')
  const [lastVersion, setLastVersion] = useState<number>(0)
  const lastVersionRef = useRef<number>(0)
  const onEventRef = useRef(onEvent)
  onEventRef.current = onEvent

  useEffect(() => {
    let cancelled = false
    let ws: WebSocket | null = null
    let timer: number | null = null
    let attempt = 0

    const connect = () => {
      if (cancelled) return
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const url = `${proto}//${window.location.host}/ws`
      setWsStatus(attempt === 0 ? 'reconnecting' : 'offline')

      try {
        ws = new WebSocket(url)
      } catch {
        scheduleReconnect()
        return
      }

      ws.onopen = () => {
        if (cancelled) return
        attempt = 0
        setWsStatus('live')
      }

      ws.onmessage = (msg) => {
        if (cancelled) return
        try {
          const evt = JSON.parse(msg.data) as RealtimeEvent
          if (typeof evt.version === 'number') {
            if (evt.event_type === 'hello' && lastVersionRef.current > 0 && evt.version > lastVersionRef.current) {
              onEventRef.current({ ...evt, event_type: 'resync_required' })
            }
            lastVersionRef.current = Math.max(lastVersionRef.current, evt.version)
            setLastVersion(lastVersionRef.current)
          }
          if (evt.event_type !== 'hello') {
            onEventRef.current(evt)
          }
        } catch {
          // Ignore malformed non-JSON frames
        }
      }

      ws.onclose = () => {
        if (cancelled) return
        setWsStatus('reconnecting')
        scheduleReconnect()
      }

      ws.onerror = () => {
        ws?.close()
      }
    }

    const scheduleReconnect = () => {
      if (cancelled) return
      const delay = Math.min(10000, 1000 * Math.pow(2, attempt))
      attempt += 1
      timer = window.setTimeout(connect, delay)
    }

    connect()

    return () => {
      cancelled = true
      if (timer !== null) window.clearTimeout(timer)
      ws?.close()
    }
  }, [])

  return { wsStatus, lastVersion }
}
