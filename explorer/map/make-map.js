// Draws the base map once and saves it as ../map.json, so the site build needs no packages.
//   npm install && npm run build
// Shapes: us-atlas (US Census Bureau) and world-atlas (Natural Earth), both ISC, underlying data in the public domain.
import fs from 'node:fs';
import {createRequire} from 'node:module';
import {geoConicEqualArea, geoPath} from 'd3-geo';
import * as topo from 'topojson-client';
import {presimplify, quantile, simplify} from 'topojson-simplify';

const require = createRequire(import.meta.url);
const read = f => JSON.parse(fs.readFileSync(require.resolve(f)));
const simp = (o, q) => { const p = presimplify(o); return simplify(p, quantile(p, q)); };

// Adds points along long straight edges so they curve with the projection
const dense = f => {
  const ring = c => c.flatMap((p, i) => {
    const q = c[i + 1];
    if (!q) return [p];
    const n = Math.max(1, Math.ceil(Math.abs(q[0] - p[0])));
    return Array.from({length: n}, (_, j) => [p[0] + (q[0] - p[0]) * j / n, p[1] + (q[1] - p[1]) * j / n]);
  });
  const g = f.geometry || f;
  return {type: g.type, coordinates: g.type === 'Polygon' ? g.coordinates.map(ring) : g.coordinates.map(a => a.map(ring))};
};

// What build.py needs to place a site: x = tx + k * raw_x, y = ty - k * raw_y
const params = (pr, parallels, lon0) => {
  const [a, b] = parallels.map(d => d * Math.PI / 180), n = (Math.sin(a) + Math.sin(b)) / 2, c = 1 + Math.sin(a) * (2 * n - Math.sin(a));
  const lat = parallels[0], rawY = Math.sqrt(c) / n - Math.sqrt(c - 2 * n * Math.sin(lat * Math.PI / 180)) / n;
  const [x, y] = pr([lon0, lat]), k = pr.scale();
  return {parallels, lon0, k, tx: x, ty: y + k * rawY};
};

const W = 860, H = 560;
const main = geoConicEqualArea().parallels([29.5, 49]).rotate([97, 0]).fitExtent([[14, 14], [W - 14, H - 14]], {type: 'MultiPoint', coordinates: [[-124.6, 48.3], [-124.3, 40.4], [-117, 32.4], [-97.2, 25.6], [-80.8, 24.8], [-67, 44.8], [-118.9, 55.6], [-110, 55.8], [-95, 55]]});
main.clipExtent([[-260, -200], [W + 260, H + 200]]);
const path = geoPath(main).digits(1);

const us = simp(read('us-atlas/states-10m.json'), .82), world = simp(read('world-atlas/countries-50m.json'), .35);
const named = (w, names) => topo.feature(w, w.objects.countries).features.filter(f => names.includes(f.properties.name));
// Alaska, Hawaii and the territories have no sites and are left off
const states = us.objects.states.geometries.filter(g => !['02', '15', '72', '78', '66', '60', '69'].includes(g.id));

// Inset for Ireland and the UK, in its own frame
const IW = 100, IH = 118;
const small = geoConicEqualArea().parallels([51, 57]).rotate([5, 0]).fitExtent([[5, 16], [IW - 5, IH - 5]], {type: 'MultiPoint', coordinates: [[-10.5, 51.4], [1.8, 51], [-5.5, 50], [-5, 58.7], [-3, 58.7]]});
small.clipExtent([[0, 17], [IW, IH]]);
const isles = named(simp(read('world-atlas/countries-50m.json'), .2), ['Ireland', 'United Kingdom']);

fs.writeFileSync(new URL('../map.json', import.meta.url), JSON.stringify({
  W, H,
  nb: named(world, ['Canada', 'Mexico', 'Cuba', 'Bahamas']).map(f => path(dense(f))).join(''),
  nation: path(dense(topo.merge(us, states))),
  mesh: path(topo.mesh(us, {type: 'GeometryCollection', geometries: states}, (a, b) => a !== b)),
  inset: {w: IW, h: IH, d: isles.map(geoPath(small).digits(1)).join('')},
  projection: {main: params(main, [29.5, 49], -97), inset: params(small, [51, 57], -5)},
}) + '\n');
