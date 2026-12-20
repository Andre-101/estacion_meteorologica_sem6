/*
 * Dashboard layout and widget/grid structure adapted from CoreUI Free React Admin Template
 * src/views/dashboard/Dashboard.jsx, src/views/widgets/WidgetsDropdown.jsx
 * MIT license; copyright creativeLabs Łukasz Holeczek (see LICENSE-CoreUI.txt).
 */
import React from 'react'
import {
  CCard, CCardBody, CCardHeader, CCol, CRow, CWidgetStatsA,
  CTable, CTableBody, CTableDataCell, CTableHead, CTableHeaderCell, CTableRow, CButton,
} from '@coreui/react'
import { Chart as ChartJS, CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend } from 'chart.js'
import { Line } from 'react-chartjs-2'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend)
export const fmt = value => value == null ? '—' : Number(value).toLocaleString('es-CO', { maximumFractionDigits: 1, minimumFractionDigits: 1 })
const datetime = new Intl.DateTimeFormat('es-CO', { dateStyle: 'short', timeStyle: 'medium', hourCycle: 'h23', timeZone: 'America/Bogota' })
export const fecha = value => value ? datetime.format(new Date(value)) : 'Sin lecturas'
const shortDate = new Intl.DateTimeFormat('es-CO', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: 'America/Bogota' })

export function CurrentCards({ current, sensor }) {
  return <CRow xs={{ gutter: 3 }} className="mb-4">
    <CCol xs={12} sm={6} xl={3}><CWidgetStatsA className="metric-card temp" value={current ? fmt(current.temperatura) + ' °C' : '—'} title="Temperatura actual" /></CCol>
    <CCol xs={12} sm={6} xl={3}><CWidgetStatsA className="metric-card humidity" value={current ? fmt(current.humedad) + ' %' : '—'} title="Humedad relativa" /></CCol>
    <CCol xs={12} sm={6} xl={3}><CWidgetStatsA className="metric-card time" value={fecha(current?.fecha)} title="Última medición · COT" /></CCol>
    <CCol xs={12} sm={6} xl={3}><CWidgetStatsA className="metric-card device" value={sensor} title="Dispositivo seleccionado" /></CCol>
  </CRow>
}

const colors = { temperatura: '#c75b25', humedad: '#087e9a' }
const dataset = (rows, key, axis) => ({
  label: key === 'temperatura' ? 'Temperatura (°C)' : 'Humedad (%)',
  data: rows.map(row => Number(row[key])),
  borderColor: colors[key], backgroundColor: colors[key], yAxisID: axis,
  pointRadius: rows.length > 150 ? 0 : 2, tension: 0.15, borderWidth: 2
})
const options = (variable, daily = false) => ({
  responsive: true, maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  plugins: { legend: { display: daily, position: 'top' } },
  scales: {
    x: { title: { display: true, text: daily ? 'Fecha (COT)' : 'Fecha y hora (COT)' }, ticks: { maxTicksLimit: 6 } },
    y: { title: { display: true, text: daily || variable === 'temperatura' ? 'Temperatura (°C)' : 'Humedad (%)' }, ...(variable === 'humedad' ? { min: 0, max: 100 } : {}) },
    ...(daily ? { humidity: { position: 'right', min: 0, max: 100, title: { display: true, text: 'Humedad (%)' }, grid: { drawOnChartArea: false } } } : {})
  }
})

function ChartCard({ title, data, variable, daily = false }) {
  const labels = data.map(r => daily ? r.dia : shortDate.format(new Date(r.fecha)))
  const datasets = daily ? [dataset(data, 'temperatura', 'y'), dataset(data, 'humedad', 'humidity')] : [dataset(data, variable, 'y')]
  return <CCard className="h-100 chart-card"><CCardHeader>{title}</CCardHeader><CCardBody>
    {data.length ? <div className="chart-area"><Line data={{ labels, datasets }} options={options(variable, daily)} role="img" aria-label={title} /></div> : <div className="empty">No hay mediciones en este periodo.</div>}
  </CCardBody></CCard>
}

export function Charts({ series, daily }) {
  return <CRow xs={{ gutter: 3 }} className="mb-4">
    <CCol xs={12} lg={6}><ChartCard title="Evolución de temperatura" data={series} variable="temperatura" /></CCol>
    <CCol xs={12} lg={6}><ChartCard title="Evolución de humedad" data={series} variable="humedad" /></CCol>
    <CCol xs={12}><ChartCard title="Promedios diarios" data={daily} daily /></CCol>
  </CRow>
}

export function HistoryTable({ history, page, setPage, loading }) {
  const total = history?.total ?? 0
  const maxPage = Math.max(1, Math.ceil(total / 10))
  return <CCard className="mb-4"><CCardHeader>Mediciones históricas <span className="text-body-secondary fw-normal">· {total} registros</span></CCardHeader>
    <CCardBody>
      <CTable responsive hover align="middle" className="mb-0" striped>
        <CTableHead><CTableRow>
          {['ID lectura', 'Dispositivo', 'Fecha / hora (COT)', 'Temperatura (°C)', 'Humedad (%)'].map(label => <CTableHeaderCell key={label} scope="col">{label}</CTableHeaderCell>)}
        </CTableRow></CTableHead>
        <CTableBody>{history?.items?.map(r =>
          <CTableRow key={r.id}><CTableDataCell>{r.id}</CTableDataCell><CTableDataCell>{r.sensor_id}</CTableDataCell>
            <CTableDataCell className="text-nowrap">{fecha(r.fecha)}</CTableDataCell><CTableDataCell>{fmt(r.temperatura)}</CTableDataCell><CTableDataCell>{fmt(r.humedad)}</CTableDataCell></CTableRow>
        )}</CTableBody>
      </CTable>
      {!history?.items?.length && <p className="empty">No hay registros para los filtros seleccionados.</p>}
      <div className="pagination-bar"><CButton color="secondary" variant="outline" disabled={page <= 1 || loading} onClick={() => setPage(page - 1)}>Anterior</CButton>
        <span>Página {page} de {maxPage}</span>
        <CButton color="secondary" variant="outline" disabled={page >= maxPage || loading} onClick={() => setPage(page + 1)}>Siguiente</CButton>
      </div>
    </CCardBody>
  </CCard>
}
