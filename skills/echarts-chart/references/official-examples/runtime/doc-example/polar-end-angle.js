/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Fpolar-end-angle
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
option = {
    tooltip: {},
    angleAxis: {
        type: 'category',
        endAngle: -180,
        data: ['S1', 'S2', 'S3']
    },
    radiusAxis: {},
    polar: {},
    series: [{
            type: 'bar',
            polarIndex: 0,
            data: [1, 2, 3],
            coordinateSystem: 'polar'
        }]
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
