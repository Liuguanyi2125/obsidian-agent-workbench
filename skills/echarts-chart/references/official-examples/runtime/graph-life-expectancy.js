/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=graph-life-expectancy
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: ok
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: Graph Life Expectancy
category: graph
titleCN: 预期寿命
difficulty: 7
*/
$.get(ROOT_PATH + '/data/asset/data/life-expectancy.json', function (rawData) {
    const series = [];
    rawData.counties.forEach(function (country) {
        const data = rawData.series.map(function (yearData) {
            const item = yearData.filter(function (item) {
                return item[3] === country;
            })[0];
            return {
                label: {
                    show: +item[4] % 20 === 0 && +item[4] > 1940,
                    position: 'top'
                },
                emphasis: {
                    label: {
                        show: true
                    }
                },
                name: item[4],
                value: item
            };
        });
        var links = data.map(function (item, idx) {
            return {
                source: idx,
                target: idx + 1
            };
        });
        links.pop();
        series.push({
            name: country,
            type: 'graph',
            coordinateSystem: 'cartesian2d',
            data: data,
            links: links,
            edgeSymbol: ['none', 'arrow'],
            edgeSymbolSize: 5,
            legendHoverLink: false,
            lineStyle: {
                color: '#333'
            },
            itemStyle: {
                borderWidth: 1,
                borderColor: '#333'
            },
            label: {
                color: '#333',
                position: 'right'
            },
            symbolSize: 10,
            animationDelay: function (idx) {
                return idx * 100;
            }
        });
    });
    option = {
        visualMap: {
            show: false,
            min: 0,
            max: 100,
            dimension: 1
        },
        legend: {
            data: rawData.counties,
            selectedMode: 'single',
            right: 100
        },
        grid: {
            left: 0,
            bottom: 0,
            containLabel: true,
            top: 80
        },
        xAxis: {
            type: 'value'
        },
        yAxis: {
            type: 'value',
            scale: true
        },
        toolbox: {
            feature: {
                dataZoom: {}
            }
        },
        dataZoom: {
            type: 'inside'
        },
        series: series
    };
    myChart.setOption(option);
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
