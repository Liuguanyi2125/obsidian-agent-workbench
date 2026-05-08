/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=bar-polar-label-radial
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Radial Polar Bar Label Position
titleCN: 极坐标柱状图标签
category: bar
difficulty: 2
*/
option = {
    title: [
        {
            text: 'Radial Polar Bar Label Position (middle)'
        }
    ],
    polar: {
        radius: [30, '80%']
    },
    radiusAxis: {
        max: 4
    },
    angleAxis: {
        type: 'category',
        data: ['a', 'b', 'c', 'd'],
        startAngle: 75
    },
    tooltip: {},
    series: {
        type: 'bar',
        data: [2, 1.2, 2.4, 3.6],
        coordinateSystem: 'polar',
        label: {
            show: true,
            position: 'middle', // or 'start', 'insideStart', 'end', 'insideEnd'
            formatter: '{b}: {c}'
        }
    },
    animation: false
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
