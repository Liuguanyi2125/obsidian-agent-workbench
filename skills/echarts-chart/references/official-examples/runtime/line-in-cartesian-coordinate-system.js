/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=line-in-cartesian-coordinate-system
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Line Chart in Cartesian Coordinate System
category: line
titleCN: 双数值轴折线图
difficulty: 7
*/
option = {
    xAxis: {},
    yAxis: {},
    series: [
        {
            data: [
                [10, 40],
                [50, 100],
                [40, 20]
            ],
            type: 'line'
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
