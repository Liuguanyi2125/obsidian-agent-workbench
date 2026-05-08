/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=treemap-simple
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Basic Treemap
category: treemap
titleCN: 基础矩形树图
*/
option = {
    series: [
        {
            type: 'treemap',
            data: [
                {
                    name: 'nodeA', // First tree
                    value: 10,
                    children: [
                        {
                            name: 'nodeAa', // First leaf of first tree
                            value: 4
                        },
                        {
                            name: 'nodeAb', // Second leaf of first tree
                            value: 6
                        }
                    ]
                },
                {
                    name: 'nodeB', // Second tree
                    value: 20,
                    children: [
                        {
                            name: 'nodeBa', // Son of first tree
                            value: 20,
                            children: [
                                {
                                    name: 'nodeBa1', // Granson of first tree
                                    value: 20
                                }
                            ]
                        }
                    ]
                }
            ]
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
