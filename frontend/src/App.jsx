import React, { useEffect, useState } from 'react'
import { CButton, CCard, CCardBody, CFormInput, CFormSelect, CAlert, CSpinner } from '@coreui/react'
import { get, historySeries } from './api.js'
import { CurrentCards, Charts, HistoryTable, fecha } from './components.jsx'

const REFRESH_MS = 30_000
const dateCOT = (value) => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota', year: 'numeric', month: '2-digit', day: '2-digit' }).format(value)
const defaultDate = () => ({ fecha_inicio: dateCOT(new Date(Date.now() - 6 * 86400000)), fecha_fin: dateCOT(new Date()) })

export default function App() {
  const [sensor, setSensor] = useState('ESP32-001')
  const [sensors, setSensors] = useState([])
  const [dates, setDates] = useState(defaultDate)
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [lastRefresh, setLastRefresh] = useState(null)
  const [data, setData] = useState({ current: null, series: [], daily: [], history: null })
  const invalid = dates.fecha_inicio && dates.fecha_fin && dates.fecha_inicio > dates.fecha_fin

  useEffect(() => {
    const id = setInterval(() => setRevision(n => n + 1), REFRESH_MS)
    return () => clearInterval(id)
  }, [])
  useEffect(() => {
    const abort = new AbortController()
    let isActive = true
    if (invalid) {
      setLoading(false)
      setError('La fecha inicial no puede ser posterior a la fecha final.')
      setData({ current: null, series: [], daily: [], history: null })
      return () => abort.abort()
    }
    setLoading(true)
    setError('')
    const filters = { sensor_id: sensor, ...dates }
    Promise.all([
      get('/sensores', {}, abort.signal),
      get('/lecturas/ultima', { sensor_id: sensor }, abort.signal),
      historySeries(filters, abort.signal),
      get('/lecturas/promedios', filters, abort.signal),
      get('/lecturas', { ...filters, page, page_size: 10 }, abort.signal)
    ]).then(([devices, current, series, daily, history]) => {
      if (!isActive) return
      setSensors(devices)
      const lastPage = Math.max(1, Math.ceil(history.total / 10))
      if (page > lastPage) { setPage(lastPage); return }
      setData({ current, series, daily, history })
      setLastRefresh(new Date().toISOString())
    }).catch(e => {
      if (!isActive || e.name === 'AbortError') return
      setError('No fue posible conectar con el backend. Verifica FastAPI y MySQL. ' + e.message)
      setData({ current: null, series: [], daily: [], history: null })
    }).finally(() => { if (isActive) setLoading(false) })
    return () => { isActive = false; abort.abort() }
  }, [sensor, dates, page, revision, invalid])

  const changeSensor = e => { setSensor(e.target.value); setPage(1); setData({ current: null, series: [], daily: [], history: null }) }
  const changeDate = (key, value) => { setDates(old => ({ ...old, [key]: value })); setPage(1); setData(old => ({ ...old, series: [], daily: [], history: null })) }
  const refresh = () => setRevision(n => n + 1)
  const clear = () => { setDates({ fecha_inicio: '', fecha_fin: '' }); setPage(1); setData(old => ({ ...old, series: [], daily: [], history: null })) }

  return <div className="wrapper d-flex flex-column min-vh-100">
    <header className="app-header"><div className="header-content"><a className="brand" href="#inicio"><span className="brand-icon">☁</span> Estación meteorológica</a><nav aria-label="Navegación"><a href="#inicio">Resumen</a><a href="#graficos">Gráficos</a><a href="#historial">Historial</a></nav><span className="course">BIU · SEM6</span></div></header>
    <main id="inicio" className="body flex-grow-1 dashboard">
      <div className="heading"><div><h1>Monitor ambiental</h1><p>Temperatura y humedad · ESP32 / DHT22</p></div>
        <div className="status" aria-live="polite"><span className={'dot ' + (error ? 'offline' : loading ? 'pending' : 'online')}></span>{loading ? 'Actualizando…' : error ? 'Sin conexión / consulta inválida' : 'API conectada'}<small>{lastRefresh ? 'Última consulta: ' + fecha(lastRefresh) : 'Actualización cada 30 s'}</small></div></div>
      <CCard className="mb-4"><CCardBody>
        <div className="filter-grid">
          <div><CFormSelect id="sensor" label="Dispositivo" value={sensor} onChange={changeSensor}>
            {(sensors.length ? sensors : [{ sensor_id: sensor, nombre: sensor }]).map(d => <option key={d.sensor_id} value={d.sensor_id}>{d.sensor_id} · {d.nombre}</option>)}
          </CFormSelect></div>
          <div><CFormInput id="fecha-inicio" type="date" label="Fecha inicial" value={dates.fecha_inicio} onChange={e => changeDate('fecha_inicio', e.target.value)} /></div>
          <div><CFormInput id="fecha-fin" type="date" label="Fecha final" value={dates.fecha_fin} onChange={e => changeDate('fecha_fin', e.target.value)} /></div>
          <div className="filter-actions"><CButton color="primary" onClick={refresh} disabled={loading || !!invalid}>{loading ? <CSpinner size="sm" /> : '↻'} Actualizar</CButton><CButton color="secondary" variant="outline" onClick={clear}>Limpiar</CButton></div>
        </div>
        <small className="text-body-secondary">El rango se aplica a gráficos y tabla. Las tarjetas muestran siempre la última medición del dispositivo.</small>
      </CCardBody></CCard>
      {loading && <div className="loading" role="status"><CSpinner size="sm" /> Consultando mediciones…</div>}
      {error && <CAlert color="danger" role="alert">{error}</CAlert>}
      {!loading && !error && !data.current && <CAlert color="info">El dispositivo aún no tiene lecturas.</CAlert>}
      <CurrentCards current={data.current} sensor={sensor} />
      <section id="graficos" aria-label="Gráficos de mediciones"><Charts series={data.series} daily={data.daily} /></section>
      <section id="historial" aria-label="Historial"><HistoryTable history={data.history} page={page} setPage={setPage} loading={loading} /></section>
    </main>
    <footer className="app-footer">CSE6011 · Semana 6 <span>Plantilla <a href="https://github.com/coreui/coreui-free-react-admin-template">CoreUI Free React Admin Template</a> · MIT</span></footer>
  </div>
}
