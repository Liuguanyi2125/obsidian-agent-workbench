/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Fsunburst-color
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
option = {
    series: {
        type: 'sunburst',
        data: [{
                name: 'A',
                value: 10,
                children: [{
                        value: 3,
                        name: 'Aa',
                        itemStyle: {
                            color: 'red'
                        }
                    }, {
                        value: 5,
                        name: 'Ab'
                    }]
            }, {
                name: 'B',
                children: [{
                        name: 'Ba',
                        value: 4
                    }, {
                        name: 'Bb',
                        value: 2
                    }],
                itemStyle: {
                    color: 'red'
                }
            }, {
                name: 'C',
                value: 3
            }],
        itemStyle: {
            color: '#aaa'
        },
        levels: [{
            // 留给数据下钻的节点属性
            }, {
                itemStyle: {
                    color: 'blue'
                }
            }]
    }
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
