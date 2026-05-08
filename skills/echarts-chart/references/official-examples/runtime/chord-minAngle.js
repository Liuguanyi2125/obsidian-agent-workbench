/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=chord-minAngle
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Chord minAngle
category: chord
titleCN: 和弦图 minAngle
difficulty: 1
since: 6.0.0
*/
option = {
    tooltip: {},
    legend: {},
    series: [
        {
            type: 'chord',
            label: { show: true },
            minAngle: 30,
            data: [
                { name: 'A' },
                { name: 'B' },
                { name: 'C' },
                { name: 'D' },
                { name: 'E' },
                { name: 'F' }
            ],
            links: [
                { source: 'A', target: 'B', value: 40 },
                { source: 'B', target: 'C', value: 20 },
                { source: 'E', target: 'A', value: 5 }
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
