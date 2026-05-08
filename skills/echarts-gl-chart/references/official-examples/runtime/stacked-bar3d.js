/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=stacked-bar3d&gl=1
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: runtime-dependency
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Stacked Bar3D
category: bar3D
titleCN: 三维堆叠柱状图
*/
$.getScript(CDN_PATH + 'simplex-noise@2.4.0/simplex-noise.js').done(function () {
    function generateData() {
        var data = [];
        var noise = new SimplexNoise(Math.random);
        for (var i = 0; i <= 10; i++) {
            for (var j = 0; j <= 10; j++) {
                var value = noise.noise2D(i / 5, j / 5);
                data.push([i, j, value * 2 + 4]);
            }
        }
        return data;
    }
    var series = [];
    for (var i = 0; i < 10; i++) {
        series.push({
            type: 'bar3D',
            data: generateData(),
            stack: 'stack',
            shading: 'lambert',
            emphasis: {
                label: {
                    show: false
                }
            }
        });
    }
    myChart.setOption({
        xAxis3D: {
            type: 'value'
        },
        yAxis3D: {
            type: 'value'
        },
        zAxis3D: {
            type: 'value'
        },
        grid3D: {
            viewControl: {
            // autoRotate: true
            },
            light: {
                main: {
                    shadow: true,
                    quality: 'ultra',
                    intensity: 1.5
                }
            }
        },
        series: series
    });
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
