/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Ftext-block-fragment
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
option = {
    series: [
        {
            type: 'scatter',
            data: [[0, 0]],
            symbolSize: 1,
            label: {
                show: true,
                formatter: [
                    'The whole box is a {term|Text Block}, with',
                    'red border and grey background.',
                    '{fragment1|A Text Fragment} {fragment2|Another Text Fragment}',
                    'Text fragments can be customized.'
                ].join('\n'),
                backgroundColor: '#eee',
                // borderColor: '#333',
                borderColor: 'rgb(199,86,83)',
                borderWidth: 2,
                borderRadius: 5,
                padding: 10,
                color: '#000',
                fontSize: 14,
                shadowBlur: 3,
                shadowColor: '#888',
                shadowOffsetX: 0,
                shadowOffsetY: 3,
                lineHeight: 30,
                rich: {
                    term: {
                        fontSize: 18,
                        color: 'rgb(199,86,83)'
                    },
                    fragment1: {
                        backgroundColor: '#000',
                        color: 'yellow',
                        padding: 5
                    },
                    fragment2: {
                        backgroundColor: '#339911',
                        color: '#fff',
                        borderRadius: 15,
                        padding: 5
                    }
                }
            }
        }
    ],
    xAxis: {
        axisLabel: { show: false },
        axisLine: { show: false },
        splitLine: { show: false },
        axisTick: { show: false },
        min: -1,
        max: 1
    },
    yAxis: {
        axisLabel: { show: false },
        axisLine: { show: false },
        splitLine: { show: false },
        axisTick: { show: false },
        min: -1,
        max: 1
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
