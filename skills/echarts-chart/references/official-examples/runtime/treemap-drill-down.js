/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=treemap-drill-down
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: ok
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: ECharts Option Query
category: treemap
titleCN: ECharts 配置项查询分布
*/
const uploadedDataURL = ROOT_PATH + '/data/asset/data/ec-option-doc-statistics-201604.json';
myChart.showLoading();
$.getJSON(uploadedDataURL, function (rawData) {
    myChart.hideLoading();
    function convert(source, target, basePath) {
        for (let key in source) {
            let path = basePath ? basePath + '.' + key : key;
            if (!key.match(/^\$/)) {
                target.children = target.children || [];
                const child = {
                    name: path
                };
                target.children.push(child);
                convert(source[key], child, path);
            }
        }
        if (!target.children) {
            target.value = source.$count || 1;
        }
        else {
            target.children.push({
                name: basePath,
                value: source.$count
            });
        }
    }
    const data = {
        children: []
    };
    convert(rawData, data, '');
    myChart.setOption((option = {
        title: {
            text: 'ECharts Options',
            subtext: '2016/04',
            left: 'leafDepth'
        },
        tooltip: {},
        series: [
            {
                name: 'option',
                type: 'treemap',
                visibleMin: 300,
                data: data.children,
                leafDepth: 2,
                levels: [
                    {
                        itemStyle: {
                            borderColor: '#555',
                            borderWidth: 4,
                            gapWidth: 4
                        }
                    },
                    {
                        colorSaturation: [0.3, 0.6],
                        itemStyle: {
                            borderColorSaturation: 0.7,
                            gapWidth: 2,
                            borderWidth: 2
                        }
                    },
                    {
                        colorSaturation: [0.3, 0.5],
                        itemStyle: {
                            borderColorSaturation: 0.6,
                            gapWidth: 1
                        }
                    },
                    {
                        colorSaturation: [0.3, 0.5]
                    }
                ]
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
