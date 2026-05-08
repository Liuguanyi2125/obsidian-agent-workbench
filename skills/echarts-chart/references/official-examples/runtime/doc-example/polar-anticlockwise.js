/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Fpolar-anticlockwise
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
option = {
    polar: {},
    angleAxis: {
        min: 0,
        max: 360,
        interval: 30,
        clockwise: false
    },
    radiusAxis: {
        min: 0,
        max: 10,
        interval: 2
    },
    series: []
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
