/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=graph-force-dynamic
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Graph Dynamic
category: graph
shotDelay: 5000
titleCN: 动态增加图节点
difficulty: 6
*/
const data = [
    {
        fixed: true,
        x: myChart.getWidth() / 2,
        y: myChart.getHeight() / 2,
        symbolSize: 20,
        id: '-1'
    }
];
const edges = [];
option = {
    series: [
        {
            type: 'graph',
            layout: 'force',
            animation: false,
            data: data,
            force: {
                // initLayout: 'circular'
                // gravity: 0
                repulsion: 100,
                edgeLength: 5
            },
            edges: edges
        }
    ]
};
setInterval(function () {
    data.push({
        id: data.length + ''
    });
    var source = Math.round((data.length - 1) * Math.random());
    var target = Math.round((data.length - 1) * Math.random());
    if (source !== target) {
        edges.push({
            source: source,
            target: target
        });
    }
    myChart.setOption({
        series: [
            {
                roam: true,
                data: data,
                edges: edges
            }
        ]
    });
    // console.log('nodes: ' + data.length);
    // console.log('links: ' + data.length);
}, 200);


try {
  if (typeof option !== 'undefined' && option && typeof myChart !== 'undefined' && myChart && typeof myChart.setOption === 'function') {
    myChart.setOption(option);
  }
} catch (error) {
  setTimeout(function () {
    throw error;
  });
}
