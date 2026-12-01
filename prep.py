"""Načte body budov z RSO, převede S-JTSK -> WGS84 a spočítá medián zeměpisné délky obyvatel."""
import glob, sys
import numpy as np, pandas as pd
import pyogrio.raw as raw
from pyproj import Transformer

src = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob('data/raw/*.shp'))[0]
cols = ['idob', 'budobyev', 'naz_obec', 'jtsk_x', 'jtsk_y']
meta, _, _, fields = raw.read(src, columns=cols, read_geometry=False)
df = pd.DataFrame({n: f for n, f in zip(meta['fields'], fields)})
assert df.idob.is_unique, 'očekávám jeden řádek na budovu'

# Klasické S-JTSK: jtsk_y = západní souřadnice, jtsk_x = jižní. EPSG:5514 má E = -Y, N = -X.
t = Transformer.from_crs(5514, 4326, always_xy=True)
df['lon'], df['lat'] = t.transform(-df.jtsk_y.values, -df.jtsk_x.values)

pop = df.budobyev.values.astype(np.int64)
o = np.argsort(df.lon.values); cs = np.cumsum(pop[o]); tot = int(cs[-1])
med = df.lon.values[o][np.searchsorted(cs, tot / 2)]
west = int(pop[df.lon.values < med].sum())
print(f'budov: {len(df):,}  obyvatel: {tot:,}')
print(f'medián délky: {med:.4f}° E  (západ {west:,} / východ {tot - west:,})')

# Popisky měst: populačně vážený střed obce
w = df.assign(w=pop + 1e-9)
cities = w.groupby('naz_obec').apply(lambda s: pd.Series({
    'pop': s.budobyev.sum(),
    'lon': np.average(s.lon, weights=s.w),
    'lat': np.average(s.lat, weights=s.w)}))
cities.sort_values('pop', ascending=False).head(40).to_csv('data/cities.csv')
df[['lon', 'lat', 'budobyev']].to_parquet('data/pts.parquet')
