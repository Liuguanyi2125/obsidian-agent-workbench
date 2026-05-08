# ECharts Official Examples Audit

## Source

| field | value |
| --- | --- |
| source repo | https://github.com/apache/echarts-examples.git |
| source ref | refs/heads/gh-pages |
| source commit | 3b419dd6bb0497044f857b332d97be7e71a9bd20 |
| clone commit | 3b419dd6bb0497044f857b332d97be7e71a9bd20 |
| audit time | 2026-05-08T09:15:31.297Z |
| refs root | /Users/fangyuan/Documents/New project |

## Count Reconciliation

| group | actual examples | expected examples | actual categories | expected categories | empty category | manual review | external asset | missing code | transpile failures | import/export residual |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| echarts | 377 | 377 | 33 | 33 | 81 | 0 | 98 | 0 | 0 | 0 |
| echarts-gl | 59 | 59 | 12 | 12 | 0 | 0 | 47 | 0 | 0 | 0 |

## Count Mismatch Review

No count mismatches detected.

## Categories

### echarts

animation, animtion, bar, boxplot, calendar, candlestick, chord, custom, dataZoom, dataset, funnel, gauge, geo, graph, graphic, heatmap, line, lines, map, matrix, parallel, pictorialBar, pie, radar, rich, sankey, scatter, sunburst, themeRiver, transform, tree, treemap, visualMap

### echarts-gl

bar3D, flowGL, geo3D, globe, graphGL, line3D, lines3D, linesGL, map3D, scatter3D, scatterGL, surface

## Requires Manual Review

No manual review items detected.

## Requires External Asset

| group | id | category | title | flags | url count | calls |
| --- | --- | --- | --- | --- | --- | --- |
| echarts | custom-ohlc | candlestick | OHLC Chart | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | scatter-exponential-regression | scatter | Exponential Regression | remote-url | 1 |  |
| echarts | sankey-levels | sankey | Sankey with Levels Setting | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | scatter-linear-regression | scatter | Linear Regression | remote-url | 1 |  |
| echarts | scatter-polynomial-regression | scatter | Polynomial Regression | remote-url | 1 |  |
| echarts | data-transform-filter | line | Data Transform Filter | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | dataset-encode1 | dataset | Encode and Matrix | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | geo-graph | map, graph | Geo Graph | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | graph-force | graph | Force Layout | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | graph-label-overlap | graph | Hide Overlapped Label | $.getJSON, ROOT_PATH, data/asset | 1 | $.getJSON |
| echarts | sankey-energy | sankey | Gradient Edge | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | sankey-nodeAlign-left | sankey | Node Align Left in Sankey | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | sankey-nodeAlign-right | sankey | Node Align Right in Sankey | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | confidence-band | line | Confidence Band | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | custom-gantt-flight | custom, dataZoom | Gantt Chart of Airport Flights | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | data-transform-aggregate | boxplot | Data Transform Simple Aggregate | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | flame-graph | custom | Flame graph | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | graph | graph | Les Miserables | $.getJSON, ROOT_PATH, data/asset | 1 | $.getJSON |
| echarts | line-aqi | line | Beijing AQI | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | mix-zoom-on-value | bar | Mix Zoom On Value | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | parallel-nutrients | parallel | Parallel Nutrients | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | pie-rich-text | pie, rich | Pie Special Label | ROOT_PATH, data/asset | 3 |  |
| echarts | treemap-sunburst-transition | treemap | Transition between Treemap and Sunburst | $.getJSON, ROOT_PATH, data/asset | 1 | $.getJSON |
| echarts | geo-choropleth-scatter | map, scatter | Geo Choropleth and Scatter | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | graph-circular-layout | graph | Les Miserables | $.getJSON, ROOT_PATH, data/asset | 1 | $.getJSON |
| echarts | line-race | line | Line Race | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | map-iceland-pie | map, pie | Pie Charts on GEO Map | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | scatter-nebula | scatter | Scatter Nebula | ROOT_PATH, data/asset | 1 |  |
| echarts | scatter-stream-visual | scatter | Visual interaction with stream | $.getJSON, ROOT_PATH, data/asset | 1 | $.getJSON |
| echarts | sunburst-drink | sunburst | Drink Flavors | remote-url | 1 |  |
| echarts | wind-barb | custom, dataZoom | Wind Barb | $.getJSON, ROOT_PATH, data/asset | 4 | $.getJSON |
| echarts | bar-race-country | bar | Bar Race | $.getJSON, ROOT_PATH, data/asset | 1 | $.getJSON |
| echarts | bar-rich-text | bar, rich | Weather Statistics | ROOT_PATH, data/asset | 3 |  |
| echarts | custom-hexbin | custom, map | Hexagonal Binning | $.getJSON, ROOT_PATH, data/asset | 2 | $.getJSON |
| echarts | matrix-mini-bar-geo | matrix, bar, geo | Mini Bars and Geo in Matrix | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | custom-wind | custom | Use custom series to draw wind vectors | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts | graph-life-expectancy | graph | Graph Life Expectancy | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | scatter-nutrients | scatter | Scatter Nutrients | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | scatter-nutrients-matrix | scatter | Scatter Nutrients Matrix | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | graph-webkit-dep | graph | Graph Webkit Dep | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | custom-gauge | custom | Custom Gauge | ROOT_PATH, data/asset | 1 |  |
| echarts | graph-npm | graph | NPM Dependencies | $.getJSON, ROOT_PATH, data/asset | 1 | $.getJSON |
| echarts | scatter-life-expectancy-timeline | scatter | Life Expectancy and GDP | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | scatter-painter-choice | scatter | Master Painter Color Choices Throughout History | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | candlestick-brush | candlestick | Candlestick Brush | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | effectScatter-bmap | scatter, map | Air Quality - Baidu Map | bmap, remote-url | 1 |  |
| echarts | geo-beef-cuts | map | GEO Beef Cuts | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | geo-organ | map | Organ Data with SVG | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | geo-seatmap-flight | map | Flight Seatmap with SVG | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | geo-svg-custom-effect | custom | GEO SVG with Customized Effect | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | geo-svg-lines | map | GEO SVG Lines | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | geo-svg-map | map | GEO SVG Map | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | geo-svg-scatter-simple | map | GEO SVG Scatter | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | geo-svg-traffic | map | GEO SVG Traffic | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | lines-airline | map, lines | 65k+ Airline | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | lines-ny | map, lines | Use lines to draw 1 million New York streets | ROOT_PATH, data/asset | 1 |  |
| echarts | map-bar-morph | map, animation | Morphing between Map and Bar | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | map-HK | map | Population Density of HongKong (2011) | $.get, ROOT_PATH, data/asset, remote-url | 2 | $.get |
| echarts | map-usa | map | USA Population Estimates (2012) | $.get, ROOT_PATH, data/asset, remote-url | 2 | $.get |
| echarts | map-usa-projection | map | USA Choropleth Map with Projection | $.get, ROOT_PATH, d3, data/asset, remote-url | 2 | $.get |
| echarts | pictorialBar-hill | pictorialBar | Wish List and Mountain Height | ROOT_PATH, data/asset | 2 |  |
| echarts | tree-basic | tree | From Left to Right Tree | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | tree-orient-bottom-top | tree | From Bottom to Top Tree | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | tree-orient-right-left | tree | From Right to Left Tree | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | tree-radial | tree | Radial Tree | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | tree-vertical | tree | From Top to Bottom Tree | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | treemap-disk | treemap | Disk Usage | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | treemap-drill-down | treemap | ECharts Option Query | $.getJSON, ROOT_PATH, data/asset | 1 | $.getJSON |
| echarts | treemap-obama | treemap | How $3.7 Trillion is Spent | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | treemap-show-parent | treemap | Show Parent Labels | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | treemap-visual | treemap | Gradient Mapping | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | circle-packing-with-d3 | custom | Circle Packing with d3 | $.get, ROOT_PATH, d3, data/asset | 1 | $.get |
| echarts | matrix-mbti | matrix | MBTI Partner Compatibility | remote-url | 1 |  |
| echarts | scatter-logarithmic-regression | scatter | Logarithmic Regression | remote-url | 1 |  |
| echarts | effectScatter-map | scatter | Air Quality | remote-url | 1 |  |
| echarts | heatmap-bmap | heatmap | Heatmap on Baidu Map Extension | $.get, BMap, ROOT_PATH, bmap, data/asset | 1 | $.get |
| echarts | heatmap-map | heatmap | Air Qulity | remote-url | 1 |  |
| echarts | doc-example/bar-dataZoom-filterMode |  |  | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | doc-example/bar-media-timeline |  |  | ROOT_PATH, data/asset | 2 |  |
| echarts | doc-example/candlestick-axisPointer |  |  | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | doc-example/geo-roam-indicator |  | geo roam indicator demo | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | doc-example/map-visualMap-continuous |  |  | remote-url | 1 |  |
| echarts | doc-example/map-visualMap-continuous-text |  |  | $.get, ROOT_PATH, data/asset, remote-url | 2 | $.get |
| echarts | doc-example/map-visualMap-pieces |  |  | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | doc-example/map-visualMap-piecewise-text |  |  | $.get, ROOT_PATH, data/asset, remote-url | 2 | $.get |
| echarts | doc-example/pictorialBar-graphicType |  |  | ROOT_PATH, data/asset | 1 |  |
| echarts | doc-example/pie-media |  |  | ROOT_PATH, data/asset | 2 |  |
| echarts | doc-example/scatter-visualMap-piecewise |  |  | remote-url | 1 |  |
| echarts | doc-example/title-block |  |  | ROOT_PATH, data/asset | 3 |  |
| echarts | doc-example/treemap-borderColor |  |  | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts | lines-bmap | map, lines | A Hiking Trail in Hangzhou - Baidu Map | $.get, ROOT_PATH, bmap, data/asset | 1 | $.get |
| echarts | lines-bmap-bus | map, lines | Bus Lines of Beijing - Baidu Map | $.get, ROOT_PATH, bmap, data/asset | 1 | $.get |
| echarts | lines-bmap-effect | map, lines | Bus Lines of Beijing - Line Effect | $.get, ROOT_PATH, bmap, data/asset | 1 | $.get |
| echarts | map-bin | map | Binning on Map | bmap | 0 |  |
| echarts | map-polygon | map | Draw Polygon on Map | bmap, remote-url | 1 |  |
| echarts | scatter-map | scatter | Air Quality | remote-url | 1 |  |
| echarts | scatter-map-brush | scatter | Scatter Map Brush | remote-url | 1 |  |
| echarts | scatter-weibo | scatter | Sign in of weibo | $.get, ROOT_PATH, data/asset, remote-url | 2 | $.get |
| echarts-gl | globe-echarts-gl-hello-world | globe | ECharts-GL Hello World | ROOT_PATH | 0 |  |
| echarts-gl | globe-atmosphere | globe | Globe with Atmosphere | ROOT_PATH | 0 |  |
| echarts-gl | globe-layers | globe | Globe Layers | ROOT_PATH | 0 |  |
| echarts-gl | animating-contour-on-globe | globe | Animating Contour on Globe | ROOT_PATH, d3 | 0 |  |
| echarts-gl | bar3d-dataset | bar3D | 3D Bar with Dataset | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts-gl | bar3d-global-population | bar3D | Bar3D - Global Population | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | bar3d-myth | bar3D | Bar3D - Myth | ROOT_PATH | 0 |  |
| echarts-gl | bar3d-noise-modified-from-marpi-demo | bar3D | Noise modified from marpi's demo | ROOT_PATH | 0 |  |
| echarts-gl | bar3d-voxelize-image | bar3D | Voxelize image | ROOT_PATH | 0 |  |
| echarts-gl | geo3d | geo3D | Geo3D | ROOT_PATH | 0 |  |
| echarts-gl | geo3d-with-different-height | geo3D | Geo3D with Different Height | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | global-population-bar3d-on-globe | bar3D | Global Population - Bar3D on Globe | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | global-wind-visualization | flowGL | Global wind visualization | $.getJSON, ROOT_PATH, bmap | 0 | $.getJSON |
| echarts-gl | global-wind-visualization-2 | flowGL | Global Wind Visualization 2 | $.getJSON, ROOT_PATH, bmap | 0 | $.getJSON |
| echarts-gl | globe-contour-paint | globe | Contour Paint | ROOT_PATH, d3 | 0 |  |
| echarts-gl | globe-country-carousel | globe | Country Carousel | ROOT_PATH | 0 |  |
| echarts-gl | globe-displacement | globe | Globe Displacement | ROOT_PATH | 0 |  |
| echarts-gl | globe-moon | globe | Moon | ROOT_PATH | 0 |  |
| echarts-gl | globe-with-echarts-surface | globe | Globe with ECharts Surface | ROOT_PATH | 0 |  |
| echarts-gl | graphgl-large-internet | graphGL | GraphGL - Large Internet | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | graphgl-npm-dep | graphGL | NPM Dependencies with graphGL | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | image-surface-sushuang | surface | Image Surface Sushuang | ROOT_PATH | 0 |  |
| echarts-gl | image-to-bar3d | bar3D | Image to Bar3D | ROOT_PATH | 0 |  |
| echarts-gl | iron-globe | globe | Iron globe | ROOT_PATH | 0 |  |
| echarts-gl | lines3d-airline-on-globe | lines3D | Airline on Globe | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | lines3d-flights | lines3D | Flights | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | lines3d-flights-gl | lines3D | Flights GL | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | lines3d-flights-on-geo3d | lines3D | Flights on Geo3D | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | linesGL-ny | linesGL | Use linesGL to draw 1 million New York streets | ROOT_PATH, data/asset | 1 |  |
| echarts-gl | map3d-alcohol-consumption | map3D | Map3D - Alcohol Consumption | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | map3d-buildings | map3D | Buildings | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | map3d-wood-city | map3D | Wood City | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | map3d-wood-map | map3D | 木质世界地图 | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | metal-bar3d | bar3D | Metal Bar3D | ROOT_PATH | 0 |  |
| echarts-gl | metal-surface | surface | Metal Surface | ROOT_PATH | 0 |  |
| echarts-gl | parametric-surface-rose | surface | Parametric Surface Rose | ROOT_PATH | 0 |  |
| echarts-gl | scatter3d | scatter3D | Scatter3D | $.getJSON, ROOT_PATH, data/asset | 1 | $.getJSON |
| echarts-gl | scatter3D-dataset | scatter3D | 3D Scatter with Dataset | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts-gl | scatter3d-globe-population | scatter3D | Scatter3D - Global Population | $.getJSON, ROOT_PATH | 0 | $.getJSON |
| echarts-gl | scatter3d-scatter | scatter3D | 3D Scatter with Scatter Matrix | $.get, ROOT_PATH, data/asset | 1 | $.get |
| echarts-gl | scatterGL-gps | scatterGL | 10 million Bulk GPS points | ROOT_PATH, data/asset | 1 |  |
| echarts-gl | scattergl-weibo | scatterGL | 微博签到数据点亮中国 | $.getJSON, ROOT_PATH, data/asset, remote-url | 2 | $.getJSON |
| echarts-gl | surface-breather | surface | Breather | ROOT_PATH | 0 |  |
| echarts-gl | surface-golden-rose | surface | Golden Rose | ROOT_PATH | 0 |  |
| echarts-gl | surface-leather | surface | Leather Material | ROOT_PATH | 0 |  |
| echarts-gl | surface-mollusc-shell | surface | Mollusc Shell | ROOT_PATH | 0 |  |
| echarts-gl | surface-theme-roses | surface | Theme Roses | ROOT_PATH | 0 |  |

## CORS HEAD Checks

Checked 59 URL(s). CORS limit: 120.

| status | ok | access-control-allow-origin | content-type | url | error |
| --- | --- | --- | --- | --- | --- |
| 200 | true |  | text/html | http://esa.un.org/wpp/Excel-Data/population.htm |  |
| TIMEOUT | false |  |  | http://www.census.gov/popest/data/datasets.html | cors-check-timeout |
| 403 | false |  | text/html | http://www.pm25.in |  |
| ERROR | false |  |  | http://www.thinkgis.cn/public/sina | fetch failed |
| 200 | true |  | text/html; charset=UTF-8 | http://zh.wikipedia.org/wiki/%E9%A6%99%E6%B8%AF%E8%A1%8C%E6%94%BF%E5%8D%80%E5%8A%83#cite_note-12 |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/airport-schedule.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/aqi-beijing.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/confidence-band.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/disk.tree.json |  |
| 200 | true | https://echarts.apache.org | text/javascript | https://echarts.apache.org/examples/data/asset/data/draggable.js |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/ec-option-doc-statistics-201604.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/echarts-package-size.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/energy.json |  |
| 200 | true | https://echarts.apache.org | application/octet-stream | https://echarts.apache.org/examples/data/asset/data/fake-nebula.bin |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/flare.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/flights.json |  |
| 404 | false |  | text/html; charset=iso-8859-1 | https://echarts.apache.org/examples/data/asset/data/gps/gps_ |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/hangzhou-tracks.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/house-price-area2.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/kawhi-leonard-16-17-regular.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/les-miserables.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/life-expectancy-table.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/life-expectancy.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/lines-bus.json |  |
| 404 | false |  | text/html; charset=iso-8859-1 | https://echarts.apache.org/examples/data/asset/data/links-ny/links_ny_ |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/masterPainterColorChoice.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/nba-court.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/npmdepgraph.min10.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/nutrients.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/obama_budget_proposal_2012.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/obama_budget_proposal_2012.list.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/option-view.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/product.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/stack-trace.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/stock-DJI.json |  |
| 200 | true | https://echarts.apache.org | text/javascript | https://echarts.apache.org/examples/data/asset/data/timelineGDP.js |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/webkit-dep.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/weibo.json |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/data/wind-barb-hobart.json |  |
| 200 | true | https://echarts.apache.org | image/svg+xml | https://echarts.apache.org/examples/data/asset/geo/Beef_cuts_France.svg |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/geo/HK.json |  |
| 200 | true | https://echarts.apache.org | image/svg+xml | https://echarts.apache.org/examples/data/asset/geo/MacOdrum-LV5-floorplan-web.svg |  |
| 200 | true | https://echarts.apache.org | image/svg+xml | https://echarts.apache.org/examples/data/asset/geo/Map_of_Iceland.svg |  |
| 200 | true | https://echarts.apache.org | image/svg+xml | https://echarts.apache.org/examples/data/asset/geo/Sicily_prehellenic_topographic_map.svg |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/geo/USA.json |  |
| 200 | true | https://echarts.apache.org | image/svg+xml | https://echarts.apache.org/examples/data/asset/geo/Veins_Medical_Diagram_clip_art.svg |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/geo/ch.geo.json |  |
| 200 | true | https://echarts.apache.org | image/svg+xml | https://echarts.apache.org/examples/data/asset/geo/flight-seats.svg |  |
| 200 | true | https://echarts.apache.org | application/json | https://echarts.apache.org/examples/data/asset/geo/iceland.geo.json |  |
| 200 | true | https://echarts.apache.org | image/svg+xml | https://echarts.apache.org/examples/data/asset/geo/ksia-ext-plan-min.svg |  |
| 200 | true | https://echarts.apache.org | image/png | https://echarts.apache.org/examples/data/asset/img/custom-gauge-panel.png |  |
| 200 | true | https://echarts.apache.org | image/png | https://echarts.apache.org/examples/data/asset/img/hill-Kilimanjaro.png |  |
| 200 | true | https://echarts.apache.org | image/png | https://echarts.apache.org/examples/data/asset/img/hill-Qomolangma.png |  |
| 200 | true | https://echarts.apache.org | image/png | https://echarts.apache.org/examples/data/asset/img/weather/cloudy_128.png |  |
| 200 | true | https://echarts.apache.org | image/png | https://echarts.apache.org/examples/data/asset/img/weather/showers_128.png |  |
| 200 | true | https://echarts.apache.org | image/png | https://echarts.apache.org/examples/data/asset/img/weather/sunny_128.png |  |
| 200 | true |  | text/html; charset=utf-8 | https://github.com/ecomfe/echarts-stat |  |
| TIMEOUT | false |  |  | https://worldcoffeeresearch.org/work/sensory-lexicon/ | cors-check-timeout |
| 200 | true |  | text/html | https://www.personalitydata.org/16-types/enfj-relationships#partner-matrix |  |

## Transpile Failures

No transpile failures detected.

## AST Import / Export Residuals

No residual import/export nodes detected after normalization.

## Missing Code

No missing code files detected.

## Safe-id Collisions

No safe-id collisions detected.

## Notes

- `doc-example` entries are documentation-embedded examples from the upstream metadata; they are audited here but should be retrieval-downgraded in Phase 2.
- `requiresExternalAsset` is based on AST traversal over calls, property access, string literals, and template strings.
- Phase 1 does not generate skill references or run Playwright rendering smoke tests.

