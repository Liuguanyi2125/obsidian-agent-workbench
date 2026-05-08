/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=matrix-simple
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Simple Matrix
category: matrix
titleCN: 简单的矩阵图
difficulty: 1
since: 6.0.0
*/
option = {
    matrix: {
        x: {
            data: [
                {
                    value: 'A',
                    children: [
                        'A1',
                        'A2',
                        {
                            value: 'A3',
                            children: ['A31', 'A32']
                        }
                    ]
                }
            ]
        },
        y: {
            data: ['U', 'V']
        },
        top: 150,
        bottom: 150
    },
    visualMap: {
        type: 'continuous',
        min: 0,
        max: 80,
        top: 'middle',
        dimension: 2,
        calculable: true
    },
    series: {
        type: 'heatmap',
        coordinateSystem: 'matrix',
        data: [
            ['A1', 'U', 10],
            ['A1', 'V', 20],
            ['A2', 'U', 30],
            ['A2', 'V', 40],
            ['A31', 'U', 50],
            ['A3', 'V', 60]
        ],
        label: {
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
