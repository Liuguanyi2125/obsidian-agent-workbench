/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Faxis-label-align-min-max
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
const data = [];
for (let i = 0; i < 200; ++i) {
    data.push([i, Math.floor(Math.random() * 100)]);
}
option = {
    xAxis: {
        axisLabel: {
            formatter: 'label of {value}',
            showMinLabel: true,
            showMaxLabel: true,
            alignMinLabel: 'left',
            alignMaxLabel: 'right'
        }
    },
    yAxis: {},
    series: {
        type: 'line',
        data
    },
    dataZoom: {
        type: 'slider',
        start: 20,
        end: 42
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
