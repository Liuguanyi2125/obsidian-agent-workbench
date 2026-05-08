/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=scatter-painter-choice
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: ok
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: Master Painter Color Choices Throughout History
category: scatter
titleCN: 历代绘画大师的色彩运用
difficulty: 9
*/
myChart.showLoading();
$.get(ROOT_PATH + '/data/asset/data/masterPainterColorChoice.json', function (json) {
    myChart.hideLoading();
    var data = json[0].x.map(function (x, idx) {
        return [+x, +json[0].y[idx]];
    });
    myChart.setOption((option = {
        title: {
            text: 'Master Painter Color Choices Throughout History',
            subtext: 'Data From Plot.ly',
            left: 'right'
        },
        xAxis: {
            type: 'value',
            splitLine: {
                show: false
            },
            scale: true,
            splitNumber: 5,
            max: 'dataMax',
            axisLabel: {
                formatter: function (val) {
                    return val + 's';
                }
            }
        },
        yAxis: {
            type: 'value',
            min: 0,
            max: 360,
            interval: 60,
            name: 'Hue',
            splitLine: {
                show: false
            }
        },
        series: [
            {
                name: 'scatter',
                type: 'scatter',
                symbolSize: function (val, param) {
                    return (json[0].marker.size[param.dataIndex] / json[0].marker.sizeref);
                },
                itemStyle: {
                    color: function (param) {
                        return json[0].marker.color[param.dataIndex];
                    }
                },
                data: data
            }
        ]
    }));
});


try {
  if (typeof option !== 'undefined' && option && typeof myChart !== 'undefined' && myChart && typeof myChart.setOption === 'function') {
    myChart.setOption(option);
  }
} catch (error) {
  setTimeout(function () {
    throw error;
  });
}
