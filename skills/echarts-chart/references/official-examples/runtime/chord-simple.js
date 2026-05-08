/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=chord-simple
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Basic Chord
category: chord
titleCN: 基础和弦图
difficulty: 0
since: 6.0.0
*/
option = {
    tooltip: {},
    legend: {},
    series: [
        {
            type: 'chord',
            clockwise: false,
            label: { show: true },
            lineStyle: { color: 'target' },
            data: [
                { name: 'A' },
                { name: 'B' },
                { name: 'C' },
                { name: 'D' }
            ],
            links: [
                { source: 'A', target: 'B', value: 40 },
                { source: 'A', target: 'C', value: 20 },
                { source: 'B', target: 'D', value: 20 },
            ]
        }
    ]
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
