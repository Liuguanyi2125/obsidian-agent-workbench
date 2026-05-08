/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=graph-webkit-dep
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: ok
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: Graph Webkit Dep
category: graph
titleCN: WebKit 模块关系依赖图
shotWidth: 900
difficulty: 8
*/
myChart.showLoading();
myChart.showLoading();
$.get(ROOT_PATH + '/data/asset/data/webkit-dep.json', function (webkitDep) {
    myChart.hideLoading();
    option = {
        legend: {
            data: ['HTMLElement', 'WebGL', 'SVG', 'CSS', 'Other']
        },
        series: [
            {
                type: 'graph',
                layout: 'force',
                animation: false,
                roam: true,
                roamTrigger: 'global',
                scaleLimit: {
                    max: 8,
                    min: 0.5
                },
                label: {
                    position: 'right',
                    formatter: '{b}'
                },
                draggable: true,
                data: webkitDep.nodes.map(function (node, idx) {
                    node.id = idx;
                    return node;
                }),
                categories: webkitDep.categories,
                force: {
                    edgeLength: 5,
                    repulsion: 20,
                    gravity: 0.2
                },
                edges: webkitDep.links
            }
        ],
        thumbnail: {
            width: '15%',
            height: '15%',
            windowStyle: {
                color: 'rgba(140, 212, 250, 0.5)',
                borderColor: 'rgba(30, 64, 175, 0.7)',
                opacity: 1,
            }
        }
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
