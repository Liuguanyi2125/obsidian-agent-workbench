/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=funnel-customize
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Customized Funnel
category: funnel
titleCN: 漏斗图
*/
option = {
    title: {
        text: 'Funnel'
    },
    tooltip: {
        trigger: 'item',
        formatter: '{a} <br/>{b} : {c}%'
    },
    toolbox: {
        feature: {
            dataView: { readOnly: false },
            restore: {},
            saveAsImage: {}
        }
    },
    legend: {
        data: ['Show', 'Click', 'Visit', 'Inquiry', 'Order']
    },
    series: [
        {
            name: 'Expected',
            type: 'funnel',
            left: '10%',
            width: '80%',
            label: {
                formatter: '{b}Expected'
            },
            labelLine: {
                show: false
            },
            itemStyle: {
                opacity: 0.7
            },
            emphasis: {
                label: {
                    position: 'inside',
                    formatter: '{b}Expected: {c}%'
                }
            },
            data: [
                { value: 60, name: 'Visit' },
                { value: 40, name: 'Inquiry' },
                { value: 20, name: 'Order' },
                { value: 80, name: 'Click' },
                { value: 100, name: 'Show' }
            ]
        },
        {
            name: 'Actual',
            type: 'funnel',
            left: '10%',
            width: '80%',
            maxSize: '80%',
            label: {
                position: 'inside',
                formatter: '{c}%',
                color: '#fff'
            },
            itemStyle: {
                opacity: 0.5,
                borderColor: '#fff',
                borderWidth: 2
            },
            emphasis: {
                label: {
                    position: 'inside',
                    formatter: '{b}Actual: {c}%'
                }
            },
            data: [
                { value: 30, name: 'Visit' },
                { value: 10, name: 'Inquiry' },
                { value: 5, name: 'Order' },
                { value: 50, name: 'Click' },
                { value: 80, name: 'Show' }
            ],
            // Ensure outer shape will not be over inner shape when hover.
            z: 100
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
