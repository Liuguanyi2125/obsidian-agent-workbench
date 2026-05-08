/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=scatter-large
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Large Scatter
category: scatter
titleCN: 大规模散点图
difficulty: 5
*/
function genData(len, offset) {
    let arr = new Float32Array(len * 2);
    let off = 0;
    for (let i = 0; i < len; i++) {
        let x = +Math.random() * 10;
        let y = +Math.sin(x) -
            x * (len % 2 ? 0.1 : -0.1) * Math.random() +
            (offset || 0) / 10;
        arr[off++] = x;
        arr[off++] = y;
    }
    return arr;
}
const data1 = genData(5e5);
const data2 = genData(5e5, 10);
option = {
    title: {
        text: echarts.format.addCommas(data1.length / 2 + data2.length / 2) + ' Points'
    },
    tooltip: {},
    toolbox: {
        left: 'center',
        feature: {
            dataZoom: {}
        }
    },
    legend: {
        orient: 'vertical',
        right: 10
    },
    xAxis: [{}],
    yAxis: [{}],
    dataZoom: [
        {
            type: 'inside'
        },
        {
            type: 'slider'
        }
    ],
    animation: false,
    series: [
        {
            name: 'A',
            type: 'scatter',
            data: data1,
            dimensions: ['x', 'y'],
            symbolSize: 3,
            itemStyle: {
                opacity: 0.4
            },
            large: true
        },
        {
            name: 'B',
            type: 'scatter',
            data: data2,
            dimensions: ['x', 'y'],
            symbolSize: 3,
            itemStyle: {
                opacity: 0.4
            },
            large: true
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
