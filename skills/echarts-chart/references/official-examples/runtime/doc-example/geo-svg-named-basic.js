/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Fgeo-svg-named-basic
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: remote-data
 * CORS check: not-checked
 * ROOT_PATH injected: false
 */
var svg = `<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="http://www.w3.org/2000/svg" version="1.2" fill-rule="evenodd" xml:space="preserve">
    <path name="named_rect" d="M 0,0 L 0,100 100,100 100,0 Z" fill="#765" />
    <path d="M 150,0 L 150,100 250,100 250,0 Z" fill="#567" />
</svg>
`;
echarts.registerMap('simple_svg', { svg: svg });
option = {
    geo: {
        map: 'simple_svg'
    }
};


try {
  if (typeof option !== 'undefined' && option && typeof myChart !== 'undefined' && myChart && typeof myChart.setOption === 'function') {
    myChart.setOption(option);
  }
} catch (error) {
  setTimeout(function () {
    throw error;
  });
}
