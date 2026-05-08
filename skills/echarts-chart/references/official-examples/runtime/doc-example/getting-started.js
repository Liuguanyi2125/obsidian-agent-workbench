/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Fgetting-started
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
option = {
    title: {
        text: 'ECharts Getting Started Example'
    },
    tooltip: {},
    legend: {
        data: ['sales']
    },
    xAxis: {
        data: ['Shirts', 'Cardigans', 'Chiffons', 'Pants', 'Heels', 'Socks']
    },
    yAxis: {},
    series: [
        {
            name: 'sales',
            type: 'bar',
            data: [5, 20, 36, 10, 10, 20]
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
