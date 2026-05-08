/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2FpictorialBar-repeat
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
option = {
    legend: {
        data: ['pictorialBar', 'bar']
    },
    xAxis: {
        data: ['symbolRepeat: true', 'symbolRepeat: false']
    },
    yAxis: {
        splitLine: { show: false }
    },
    animationEasing: 'elasticOut',
    series: [{
            type: 'pictorialBar',
            symbol: 'circle',
            data: [{
                    value: 29000,
                    symbolRepeat: true,
                    symbolSize: [50, 50]
                }, {
                    value: 29000,
                    symbolSize: [50, '100%']
                }]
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
