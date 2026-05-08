/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=funnel-align
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
/*
title: Funnel Compare
category: funnel
titleCN: 漏斗图(对比)
*/
option = {
    title: {
        text: 'Funnel Compare',
        subtext: 'Fake Data',
        left: 'left',
        top: 'bottom'
    },
    tooltip: {
        trigger: 'item',
        formatter: '{a} <br/>{b} : {c}%'
    },
    toolbox: {
        show: true,
        orient: 'vertical',
        top: 'center',
        feature: {
            dataView: { readOnly: false },
            restore: {},
            saveAsImage: {}
        }
    },
    legend: {
        orient: 'vertical',
        left: 'left',
        data: ['Prod A', 'Prod B', 'Prod C', 'Prod D', 'Prod E']
    },
    series: [
        {
            name: 'Funnel',
            type: 'funnel',
            width: '40%',
            height: '45%',
            left: '5%',
            top: '50%',
            funnelAlign: 'right',
            data: [
                { value: 60, name: 'Prod C' },
                { value: 30, name: 'Prod D' },
                { value: 10, name: 'Prod E' },
                { value: 80, name: 'Prod B' },
                { value: 100, name: 'Prod A' }
            ]
        },
        {
            name: 'Pyramid',
            type: 'funnel',
            width: '40%',
            height: '45%',
            left: '5%',
            top: '5%',
            sort: 'ascending',
            funnelAlign: 'right',
            data: [
                { value: 60, name: 'Prod C' },
                { value: 30, name: 'Prod D' },
                { value: 10, name: 'Prod E' },
                { value: 80, name: 'Prod B' },
                { value: 100, name: 'Prod A' }
            ]
        },
        {
            name: 'Funnel',
            type: 'funnel',
            width: '40%',
            height: '45%',
            left: '55%',
            top: '5%',
            funnelAlign: 'left',
            data: [
                { value: 60, name: 'Prod C' },
                { value: 30, name: 'Prod D' },
                { value: 10, name: 'Prod E' },
                { value: 80, name: 'Prod B' },
                { value: 100, name: 'Prod A' }
            ]
        },
        {
            name: 'Pyramid',
            type: 'funnel',
            width: '40%',
            height: '45%',
            left: '55%',
            top: '50%',
            sort: 'ascending',
            funnelAlign: 'left',
            data: [
                { value: 60, name: 'Prod C' },
                { value: 30, name: 'Prod D' },
                { value: 10, name: 'Prod E' },
                { value: 80, name: 'Prod B' },
                { value: 100, name: 'Prod A' }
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
