/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Fsunburst-label-align
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
var data = [];
for (var i = 0; i < 8; ++i) {
    data.push({
        name: 'left',
        label: {
            align: 'left',
            position: 'inside'
        },
        children: [{
                name: 'right',
                value: 1,
                label: {
                    align: 'right',
                    position: 'inside'
                }
            }]
    });
}
option = {
    series: {
        radius: ['20%', '90%'],
        type: 'sunburst',
        sort: null,
        emphasis: {
            focus: 'none'
        },
        data: data,
        label: {
            fontSize: 14
        }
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
