/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Faria-decal-simple
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
option = {
    xAxis: {
        type: 'category',
        data: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    },
    yAxis: {
        type: 'value'
    },
    series: [{
            data: [120, 200, 150, 80, 70, 110, 130],
            type: 'bar'
        }, {
            data: [20, 40, 90, 40, 30, 70, 120],
            type: 'bar'
        }, {
            data: [140, 230, 120, 50, 30, 150, 120],
            type: 'bar'
        }],
    aria: {
        enabled: true,
        decal: {
            show: true
        }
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
