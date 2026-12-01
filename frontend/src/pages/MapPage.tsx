import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { MapPin, Navigation, Plane } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTrip } from "@/context/TripContext";
import { getTripMap } from "@/lib/api";

const DAY_COLORS = ["#0F766E", "#2563EB", "#D97706", "#7C3AED", "#DC2626"];

function createOfflineCartoLayer(): L.GridLayer {
  const OfflineLayer = L.GridLayer.extend({
    createTile(coords: L.Coords) {
      const tile = document.createElement("canvas");
      const size = this.getTileSize();
      tile.width = size.x;
      tile.height = size.y;
      const ctx = tile.getContext("2d");
      if (ctx) {
        ctx.fillStyle = "#F4F1EA";
        ctx.fillRect(0, 0, size.x, size.y);
        ctx.strokeStyle = "#E5DFD3";
        ctx.lineWidth = 1;
        ctx.strokeRect(0, 0, size.x, size.y);
        ctx.strokeStyle = "#ECE7DC";
        ctx.beginPath();
        ctx.moveTo(size.x / 2, 0);
        ctx.lineTo(size.x / 2, size.y);
        ctx.moveTo(0, size.y / 2);
        ctx.lineTo(size.x, size.y / 2);
        ctx.stroke();
        ctx.fillStyle = "#94A3B8";
        ctx.font = "10px sans-serif";
        ctx.fillText(`z${coords.z} (${coords.x},${coords.y})`, 8, 16);
      }
      return tile;
    },
  });
  return new (OfflineLayer as unknown as new () => L.GridLayer)();
}

export function MapPage() {
  const { trips, activeTripId, setActiveTripId } = useTrip();
  const [selectedDay, setSelectedDay] = useState<number | "all">("all");
  const [useOsmTiles, setUseOsmTiles] = useState(false);

  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);
  const layersGroupRef = useRef<L.LayerGroup | null>(null);
  const tileLayerRef = useRef<L.Layer | null>(null);

  const mapQuery = useQuery({
    queryKey: ["trip-map", activeTripId],
    queryFn: () => getTripMap(activeTripId!),
    enabled: Boolean(activeTripId),
  });

  const mapData = mapQuery.data;

  // Initialize Leaflet map once container mounts
  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;
    const map = L.map(mapContainerRef.current, {
      center: [25.2048, 55.2708],
      zoom: 12,
      zoomControl: true,
    });
    const baseLayer = createOfflineCartoLayer().addTo(map);
    const group = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;
    tileLayerRef.current = baseLayer;
    layersGroupRef.current = group;

    return () => {
      map.stop();
      map.remove();
      mapInstanceRef.current = null;
      layersGroupRef.current = null;
      tileLayerRef.current = null;
    };
  }, [mapData?.trip_id]);

  // Switch tile layer if user toggles OSM online tiles
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map) return;
    if (tileLayerRef.current) {
      map.removeLayer(tileLayerRef.current);
    }
    const nextLayer = useOsmTiles
      ? L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
          attribution: "&copy; OpenStreetMap contributors",
        })
      : createOfflineCartoLayer();
    nextLayer.addTo(map);
    tileLayerRef.current = nextLayer;
  }, [useOsmTiles]);

  // Draw markers & daily polylines when mapData or selectedDay changes
  useEffect(() => {
    const map = mapInstanceRef.current;
    const group = layersGroupRef.current;
    if (!map || !group || !mapData) return;

    group.clearLayers();
    const boundsPoints: L.LatLngExpression[] = [];

    const visibleRoutes =
      selectedDay === "all"
        ? mapData.day_routes
        : mapData.day_routes.filter((r) => r.day_number === selectedDay);

    visibleRoutes.forEach((route) => {
      const color = DAY_COLORS[(route.day_number - 1) % DAY_COLORS.length];
      if (route.coordinates.length >= 2) {
        L.polyline(route.coordinates, {
          color,
          weight: 3.5,
          opacity: 0.85,
          dashArray: "6 4",
        }).addTo(group);
      }

      route.markers.forEach((m, idx) => {
        const latlng: L.LatLngExpression = [m.latitude, m.longitude];
        boundsPoints.push(latlng);
        const marker = L.circleMarker(latlng, {
          radius: 8,
          fillColor: color,
          color: "#FFFFFF",
          weight: 2,
          opacity: 1,
          fillOpacity: 0.95,
        });
        marker.bindPopup(
          `<div style="min-width:180px">
            <strong>Day ${m.day_number} • Stop ${idx + 1}</strong><br/>
            <span>${m.title}</span><br/>
            <small>${m.start_time}–${m.end_time} • ₹${m.estimated_cost_inr.toLocaleString("en-IN")}</small>
          </div>`
        );
        marker.addTo(group);
      });
    });

    if (boundsPoints.length > 0) {
      map.fitBounds(L.latLngBounds(boundsPoints), {
        padding: [36, 36],
        maxZoom: 13,
        animate: false,
      });
    } else {
      map.setView([mapData.center_lat, mapData.center_lon], 12, { animate: false });
    }
  }, [mapData, selectedDay]);

  if (!activeTripId || trips.length === 0) {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <CardTitle>No Trip Selected for Mapping</CardTitle>
          <CardDescription>
            Create a trip first to explore activity locations and daily routes on the interactive
            Leaflet map.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link to="/trips/new">
            <Button>
              <Plane className="h-4 w-4" /> Plan a Trip
            </Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const visibleRoutes =
    mapData?.day_routes.filter((r) => selectedDay === "all" || r.day_number === selectedDay) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">Interactive Map</h1>
            <Badge variant="warning">Synthetic Coordinates</Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            {mapData
              ? `${mapData.trip_title} • ${mapData.markers.length} mapped stops • ${mapData.total_distance_km} km (${mapData.total_transit_minutes} min total transit)`
              : "Loading route coordinates..."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {trips.length > 1 && (
            <select
              aria-label="Select trip for map"
              value={activeTripId}
              onChange={(e) => {
                setSelectedDay("all");
                setActiveTripId(e.target.value);
              }}
              className="rounded-xl border border-input bg-card px-3 py-2 text-sm"
            >
              {trips.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.title}
                </option>
              ))}
            </select>
          )}
          <Button
            size="sm"
            variant="outline"
            onClick={() => setUseOsmTiles((prev) => !prev)}
          >
            {useOsmTiles ? "Use Offline Map Grid" : "Enable Online Map Tiles"}
          </Button>
        </div>
      </div>

      {/* Day Filter Bar */}
      {mapData && (
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={selectedDay === "all" ? "default" : "outline"}
            onClick={() => setSelectedDay("all")}
          >
            All Days ({mapData.day_routes.length})
          </Button>
          {mapData.day_routes.map((route) => (
            <Button
              key={route.day_number}
              size="sm"
              variant={selectedDay === route.day_number ? "default" : "outline"}
              onClick={() => setSelectedDay(route.day_number)}
            >
              Day {route.day_number} ({route.markers.length})
            </Button>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Leaflet Canvas */}
        <Card className="overflow-hidden lg:col-span-2">
          <div
            ref={mapContainerRef}
            data-testid="leaflet-map-canvas"
            className="h-[460px] w-full"
          />
        </Card>

        {/* Route Stops Sidebar */}
        <Card className="max-h-[460px] overflow-y-auto">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <Navigation className="h-4 w-4 text-primary" /> Route Stops
            </CardTitle>
            <CardDescription>Ordered chronologically per day via NetworkX.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {visibleRoutes.map((route) => (
              <div key={route.day_number} className="space-y-2">
                <div className="flex items-center justify-between border-b border-border/60 pb-1 text-xs font-semibold">
                  <span>
                    Day {route.day_number} • {route.date}
                  </span>
                  <span className="text-muted-foreground">{route.total_distance_km} km</span>
                </div>
                {route.markers.map((marker) => (
                  <div
                    key={marker.item_id}
                    className="rounded-xl border border-border/70 bg-background/70 p-2.5 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-foreground">{marker.title}</span>
                      <Badge variant="muted">{marker.category}</Badge>
                    </div>
                    <div className="mt-1 flex items-center gap-2 text-muted-foreground">
                      <MapPin className="h-3 w-3 shrink-0" />
                      <span>
                        {marker.place_name} ({marker.start_time}–{marker.end_time})
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
