import { useEffect } from 'react'
import { GeoJSON, LayersControl, MapContainer, TileLayer, Tooltip, WMSTileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import type { Finca } from '../api'
import { colorParcela, ha, pct } from '../formato'

const CENTRO_ESPANA: [number, number] = [40.2, -3.7]

/** Encuadra el mapa en la finca cada vez que cambia. */
function Encuadrar({ finca }: { finca: Finca | null }) {
  const mapa = useMap()
  useEffect(() => {
    if (!finca?.geometria) return
    const limites = L.geoJSON(finca.geometria).getBounds()
    if (limites.isValid()) mapa.fitBounds(limites, { padding: [30, 30] })
  }, [finca, mapa])
  return null
}

interface Props {
  finca: Finca | null
  resaltada: string | null
  onResaltar: (refcat: string | null) => void
}

export function Mapa({ finca, resaltada, onResaltar }: Props) {
  return (
    <MapContainer center={CENTRO_ESPANA} zoom={6} className="mapa">
      <LayersControl position="topright">
        <LayersControl.BaseLayer checked name="Mapa (OpenStreetMap)">
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            maxZoom={19}
          />
        </LayersControl.BaseLayer>
        <LayersControl.BaseLayer name="Ortofoto (PNOA)">
          <WMSTileLayer
            url="https://www.ign.es/wms-inspire/pnoa-ma"
            layers="OI.OrthoimageCoverage"
            format="image/jpeg"
            attribution="PNOA &copy; Instituto Geográfico Nacional"
            maxZoom={20}
          />
        </LayersControl.BaseLayer>
        <LayersControl.Overlay name="Lindes del Catastro">
          <WMSTileLayer
            url="https://ovc.catastro.meh.es/Cartografia/WMS/ServidorWMS.aspx"
            layers="Catastro"
            format="image/png"
            transparent
            attribution="&copy; Dirección General del Catastro"
            maxZoom={20}
          />
        </LayersControl.Overlay>
      </LayersControl>

      {finca?.geometria && (
        // La key fuerza a redibujar: GeoJSON de react-leaflet no se entera
        // si solo cambian los datos.
        <GeoJSON
          key={`finca-${finca.id}`}
          data={finca.geometria}
          style={{ color: '#111', weight: 3, fill: false, dashArray: '6 4' }}
        />
      )}

      {finca?.parcelas.map((p, i) =>
        p.geometria ? (
          <GeoJSON
            key={`${finca.id}-${p.refcat}-${p.refcat === resaltada}`}
            data={p.geometria}
            style={{
              color: colorParcela(i),
              weight: p.refcat === resaltada ? 3 : 1,
              fillOpacity: p.refcat === resaltada ? 0.65 : 0.35,
            }}
            eventHandlers={{
              mouseover: () => onResaltar(p.refcat),
              mouseout: () => onResaltar(null),
            }}
          >
            <Tooltip sticky>
              <strong>{p.refcat}</strong>
              <br />
              {ha(p.ha_dentro)} dentro · {pct(p.pct_finca)} de la finca
            </Tooltip>
          </GeoJSON>
        ) : null,
      )}

      <Encuadrar finca={finca} />
    </MapContainer>
  )
}
