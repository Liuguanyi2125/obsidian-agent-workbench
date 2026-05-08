/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2FbarGrid-barGap
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
option = {
    xAxis: {
        data: ['a', 'b', 'c', 'd'],
        axisTick: { show: false },
        axisLabel: {
            formatter: 'barGap: \'-100%\''
        }
    },
    yAxis: {
        splitLine: { show: false }
    },
    animationDurationUpdate: 1200,
    series: [{
            type: 'bar',
            itemStyle: {
                normal: {
                    color: '#ddd'
                }
            },
            silent: true,
            barWidth: 40,
            barGap: '-100%', // Make series be overlap
            data: [60, 60, 60, 60]
        }, {
            type: 'bar',
            barWidth: 40,
            z: 10,
            data: [45, 60, 13, 25]
        }]
};
var barGaps = ['30%', '-100%'];
var loopIndex = 0;
setInterval(function () {
    var barGap = barGaps[loopIndex];
    myChart.setOption({
        xAxis: {
            axisLabel: {
                formatter: 'barGap: \'' + barGap + '\''
            }
        },
        series: [{
                barGap: barGap
            }]
    });
    loopIndex = (loopIndex + 1) % barGaps.length;
}, 2000);


try {
  if (typeof option !== 'undefined' && option && typeof myChart !== 'undefined' && myChart && typeof myChart.setOption === 'function') {
    myChart.setOption(option);
  }
} catch (error) {
  setTimeout(function () {
    throw error;
  });
}
