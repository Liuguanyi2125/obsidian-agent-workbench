/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Fsunburst-highlight-ancestor
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
option = {
    silent: true,
    series: {
        radius: ['15%', '95%'],
        center: ['50%', '60%'],
        type: 'sunburst',
        sort: null,
        emphasis: {
            focus: 'ancestor'
        },
        data: [{
                value: 10,
                children: [{
                        value: 4,
                        children: [{
                                value: 2,
                                children: [{
                                        name: 'target',
                                        value: 1
                                    }]
                            }, {
                                value: 1
                            }, {
                                value: 0.5
                            }]
                    }, {
                        value: 2
                    }]
            }, {
                value: 4,
                children: [{
                        children: [{
                                value: 2
                            }]
                    }]
            }],
        label: {
            normal: {
                rotate: 'none',
                color: '#fff'
            }
        },
        levels: [],
        itemStyle: {
            color: 'yellow',
            borderWidth: 2
        },
        emphasis: {
            itemStyle: {
                color: 'red'
            }
        },
        highlight: {
            itemStyle: {
                color: 'orange'
            }
        },
        downplay: {
            itemStyle: {
                color: '#ccc'
            }
        }
    }
};
setTimeout(function () {
    myChart.dispatchAction({
        type: 'sunburstHighlight',
        targetNodeId: 'target'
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
