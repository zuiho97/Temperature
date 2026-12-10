"""STA 141B: interactive daily summer temperature map.
Run: python interactive_temperature_map.py [--input CSV] [--output HTML]
Dependencies: pandas, folium. The HTML embeds the weather data; map tiles and
Leaflet libraries are loaded from the internet when opened in a browser.
"""
import argparse
import json
from pathlib import Path
import pandas as pd
import folium
from branca.element import MacroElement, Template

ROOT = Path(__file__).resolve().parent
# Same requested city-center coordinates as run_project.py.
CITIES = [
    ('Davis', 'Inland', 38.5449, -121.7405, 'left'),
    ('Sacramento', 'Inland', 38.5816, -121.4944, 'right'),
    ('Fresno', 'Inland', 36.7378, -119.7871, 'right'),
    ('San Francisco', 'Coastal', 37.7749, -122.4194, 'left'),
    ('Santa Cruz', 'Coastal', 36.9741, -122.0308, 'left'),
    ('Santa Barbara', 'Coastal', 34.4208, -119.6982, 'right'),
]

class Timeline(MacroElement):
    def __init__(self, dates, values):
        super().__init__()
        self._name = 'TemperatureTimeline'
        self.dates = json.dumps(dates)
        self.values = json.dumps(values, allow_nan=False)
        self.cities = json.dumps(CITIES)
        self._template = Template(r'''
{% macro header(this, kwargs) %}
<style>
body {margin:0;font-family:system-ui,Arial,sans-serif;color:#172b3b;background:#e9eff3}
.folium-map {height:100vh!important;}
#panel {position:absolute;z-index:1000;top:18px;right:18px;width:320px;max-width:calc(100vw - 36px);background:#fff;border:1px solid #cbd5df;border-radius:12px;padding:18px;box-shadow:0 4px 18px #172b3b22;box-sizing:border-box;}
#panel h1 {font-size:20px;line-height:1.2;margin:0 0 7px;font-weight:750}
#panel p {font-size:12px;color:#536578;margin:6px 0 12px;line-height:1.4}
#date {font-size:23px;font-weight:750;font-variant-numeric:tabular-nums;margin:9px 0 4px}
#timeline {width:100%;accent-color:#176b87;margin:10px 0;cursor:pointer}
.controls {display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:8px 0}
.controls button,.controls select {border:1px solid #aebdcc;background:white;border-radius:6px;padding:7px 9px;font:inherit;font-size:12px;color:#172b3b;cursor:pointer}
#play {background:#176b87;color:#fff;border-color:#176b87;min-width:72px}
#citytable {width:100%;border-collapse:collapse;font-size:13px;margin-top:9px;font-variant-numeric:tabular-nums}
#citytable td {padding:5px 2px;border-bottom:1px solid #e8edf0}
#citytable td:last-child{text-align:right;font-weight:700}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:7px;border:1px solid #0003}
#legend {margin-top:12px;font-size:11px;color:#536578}
.gradient{height:9px;border-radius:3px;margin:5px 0;background:linear-gradient(to right,#2166ac,#67a9cf,#d1e5f0,#fddbc7,#ef8a62,#b2182b)}
.legendlabels{display:flex;justify-content:space-between;font-size:10px}
.city-label {background:white!important;border:1px solid #bac7d0!important;border-radius:5px!important;padding:4px 7px!important;color:#172b3b!important;font-size:12px!important;box-shadow:0 1px 5px #0002!important;white-space:nowrap!important;}
.city-label b{font-size:13px;}
#note {font-size:10px!important;margin:10px 0 0!important}
@media(max-width:700px){ #panel{top:auto;bottom:24px;right:8px;width:calc(100vw - 16px);padding:12px;max-height:46vh;overflow:auto}#panel h1{font-size:17px}#citytable{font-size:11px}#citytable td{padding:2px}#date{font-size:18px}}
</style>
{% endmacro %}
{% macro html(this, kwargs) %}
<section id="panel" aria-label="Temperature timeline">
<h1>California summer temperatures</h1>
<p>Six cities · June–August · 2019–2025</p>
<label for="metric" style="font-size:12px;font-weight:600">Temperature metric</label>
<div class="controls"><select id="metric"><option value="0">Daily maximum (°C)</option><option value="1">Daily minimum (°C)</option></select><select id="year" aria-label="Jump to year"></select></div>
<div id="date" aria-live="polite"></div><div id="position" style="font-size:11px;color:#536578"></div>
<input id="timeline" aria-label="Observation date" type="range" min="0" value="0" step="1">
<div class="controls"><button id="prev" aria-label="Previous day">◀</button><button id="play">▶ Play</button><button id="next" aria-label="Next day">▶</button><select id="speed" aria-label="Playback speed"><option value="750">Slow</option><option value="300" selected>Normal</option><option value="100">Fast</option></select></div>
<table id="citytable" aria-label="Temperatures on selected date"><tbody></tbody></table>
<div id="legend">Temperature (°C) · fixed color scale<div class="gradient"></div><div class="legendlabels"><span>10</span><span>17</span><span>24</span><span>31</span><span>38</span><span>46</span></div></div>
<p id="note">Source: Open-Meteo ERA5 reanalysis. Dates outside June–August are skipped. ★ = maximum ≥ 32°C (study threshold). Click a city for details.</p>
</section>
{% endmacro %}
{% macro script(this, kwargs) %}
(function(){
const map = {{this._parent.get_name()}};
const dates = {{this.dates}};
const values = {{this.values}};
const cities = {{this.cities}};
const slider = document.getElementById('timeline'), metric = document.getElementById('metric'), year = document.getElementById('year');
const play = document.getElementById('play'), speed = document.getElementById('speed');
const palette = ['#2166ac','#67a9cf','#d1e5f0','#fddbc7','#ef8a62','#b2182b'];
const stops = [10,17,24,31,38,46];
let timer = null;
function color(v){
  let k=0;while(k<stops.length-2 && v>stops[k+1]) k++;
  const f=Math.max(0,Math.min(1,(v-stops[k])/(stops[k+1]-stops[k])));
  const a=palette[k].slice(1).match(/../g).map(x=>parseInt(x,16));
  const b=palette[k+1].slice(1).match(/../g).map(x=>parseInt(x,16));
  return '#'+a.map((x,i)=>Math.round(x+(b[i]-x)*f).toString(16).padStart(2,'0')).join('');
}
slider.max=dates.length-1;
for(const y of [...new Set(dates.map(d=>d.slice(0,4)))]) {const o=document.createElement('option');o.value=y;o.textContent=y;year.appendChild(o);}
const markers=cities.map(c=>L.circleMarker([c[2],c[3]],{radius:10,color:'#24394b',weight:1.5,fillOpacity:0.94}).addTo(map).bindTooltip('',{permanent:true,direction:c[4],offset:[c[4]==='left'?-12:12,0],className:'city-label'}).bindPopup(''));
function update(){
 const i=Number(slider.value), m=Number(metric.value), date=dates[i];
 document.getElementById('date').textContent=date;
 document.getElementById('position').textContent=`Summer observation ${i+1} of ${dates.length}`;
 slider.setAttribute('aria-valuetext',date);year.value=date.slice(0,4);
 let rows='';
 cities.forEach((c,j)=>{
   const [hi,lo]=values[i][j], v=m===0?hi:lo, clr=color(v), star=hi>=32?' ★':'';
   markers[j].setStyle({fillColor:clr});
   markers[j].setRadius(9);
   markers[j].setTooltipContent(`${c[0]} <b>${v.toFixed(1)}°</b>${m===0?star:''}`);
   markers[j].setPopupContent(`<b>${c[0]} · ${c[1]}</b><br>${date}<br>Daily maximum: ${hi.toFixed(1)} °C<br>Daily minimum: ${lo.toFixed(1)} °C<br>Hot day (≥ 32 °C): ${hi>=32?'Yes':'No'}`);
   rows+=`<tr><td><span class="dot" style="background:${clr}"></span>${c[0]}</td><td style="font-size:10px;color:#667889">${c[1]}</td><td>${v.toFixed(1)}°C${m===0?star:''}</td></tr>`;
 });
 document.querySelector('#citytable tbody').innerHTML=rows;
}
function stop(){if(timer!==null)clearInterval(timer);timer=null;play.textContent='▶ Play';}
function advance(n){slider.value=Math.max(0,Math.min(dates.length-1,Number(slider.value)+n));update();}
function start(){stop();if(Number(slider.value)===dates.length-1){slider.value=0;update();}play.textContent='Ⅱ Pause';timer=setInterval(()=>{if(Number(slider.value)>=dates.length-1){stop();return;}advance(1);},Number(speed.value));}
slider.addEventListener('input',()=>{stop();update();});metric.addEventListener('change',update);
year.addEventListener('change',()=>{stop();slider.value=dates.findIndex(d=>d.startsWith(year.value));update();});
play.addEventListener('click',()=>timer===null?start():stop());speed.addEventListener('change',()=>{if(timer!==null)start();});
document.getElementById('prev').addEventListener('click',()=>{stop();advance(-1);});document.getElementById('next').addEventListener('click',()=>{stop();advance(1);});
function fit(){const narrow=window.innerWidth<=700;map.fitBounds([[34.15,-122.65],[38.85,-119.45]],{paddingTopLeft:[30,35],paddingBottomRight:narrow?[20,Math.round(window.innerHeight*.46)]:[355,30]});}
window.addEventListener('resize',fit);fit();update();
})();
{% endmacro %}
''')


def main():
    default = ROOT / 'data' / 'daily_summer_2019_2025.csv'
    if not default.exists():
        default = ROOT / 'daily_summer_2019_2025.csv'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=default)
    parser.add_argument('--output', type=Path, default=ROOT / 'index.html')
    args = parser.parse_args()
    df = pd.read_csv(args.input, parse_dates=['date'])
    names = [c[0] for c in CITIES]
    df = df[df.city.isin(names) & df.date.dt.year.between(2019, 2025) & df.date.dt.month.isin([6,7,8])].copy()
    expected = pd.DatetimeIndex([d for y in range(2019,2026) for d in pd.date_range(f'{y}-06-01', f'{y}-08-31')])
    hi = df.pivot(index='date', columns='city', values='temp_max_c').reindex(index=expected, columns=names)
    lo = df.pivot(index='date', columns='city', values='temp_min_c').reindex(index=expected, columns=names)
    if hi.isna().any().any() or lo.isna().any().any():
        raise ValueError('Missing city/date temperature records; refusing to interpolate.')
    dates = expected.strftime('%Y-%m-%d').tolist()
    values = [[[float(hi.iloc[i,j]),float(lo.iloc[i,j])] for j in range(len(names))] for i in range(len(dates))]
    m = folium.Map(location=[36.7,-120.7], zoom_start=7, tiles='OpenStreetMap', zoom_snap=0.25, control_scale=True, prefer_canvas=False)
    m.get_root().header.add_child(folium.Element('<title>California Summer Temperature Timeline</title>'))
    m.add_child(Timeline(dates, values))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(args.output))
    print(f'Saved {args.output}: {len(dates)} dates, {len(names)} cities, {len(df)} observations.')

if __name__ == '__main__':
    main()
