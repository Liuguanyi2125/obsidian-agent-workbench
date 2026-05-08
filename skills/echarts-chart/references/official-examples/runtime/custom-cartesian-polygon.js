/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=custom-cartesian-polygon
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Custom Cartesian Polygon
titleCN: 自定义多边形图
category: custom
difficulty: 3
*/
const data = [];
const dataCount = 7;
for (let i = 0; i < dataCount; i++) {
    data.push([
        echarts.number.round(Math.random() * 100),
        echarts.number.round(Math.random() * 400)
    ]);
}
option = {
    tooltip: {
        trigger: 'axis'
    },
    legend: {
        data: ['bar', 'error']
    },
    dataZoom: [
        {
            type: 'slider',
            filterMode: 'none'
        },
        {
            type: 'inside',
            filterMode: 'none'
        }
    ],
    xAxis: {},
    yAxis: {},
    series: [
        {
            type: 'custom',
            renderItem: function (params, api) {
                if (params.context.rendered) {
                    return;
                }
                params.context.rendered = true;
                let points = [];
                for (let i = 0; i < data.length; i++) {
                    points.push(api.coord(data[i]));
                }
                let color = api.visual('color');
                return {
                    type: 'polygon',
                    transition: ['shape'],
                    shape: {
                        points: points
                    },
                    style: api.style({
                        fill: color,
                        stroke: echarts.color.lift(color, 0.1)
                    })
                };
            },
            clip: true,
            data: data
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
