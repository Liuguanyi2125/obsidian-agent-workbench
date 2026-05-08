/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=doc-example%2Flabel-position
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: none
 * CORS check: not-applicable
 * ROOT_PATH injected: false
 */
app.configParameters = {
    position: {
        options: [
            'left', 'right', 'top', 'bottom',
            'inside',
            'insideTop', 'insideLeft', 'insideRight', 'insideBottom',
            'insideTopLeft', 'insideTopRight', 'insideBottomLeft', 'insideBottomRight'
        ]
    },
    align: {
        options: ['left', 'center', 'right']
    },
    verticalAlign: {
        options: ['top', 'middle', 'bottom']
    },
    distance: {
        min: 0,
        max: 100
    }
};
app.config = {
    position: 'top',
    align: 'center',
    verticalAlign: 'middle',
    distance: 5,
    onChange: function () {
        myChart.setOption({
            series: {
                type: 'scatter',
                label: {
                    position: app.config.position,
                    align: app.config.align,
                    verticalAlign: app.config.verticalAlign,
                    distance: app.config.distance
                }
            }
        });
    }
};
option = {
    series: [
        {
            type: 'scatter',
            symbolSize: 360,
            symbol: 'roundRect',
            data: [[1, 1]],
            label: {
                position: app.config.position,
                align: app.config.align,
                verticalAlign: app.config.verticalAlign,
                distance: app.config.distance,
                show: true,
                formatter: [
                    'Label Text',
                ].join('\n'),
                width: 200,
                height: 60,
                backgroundColor: 'rgba(0, 255, 255, 0.3)',
                borderColor: '#555',
                borderWidth: 2,
                borderRadius: 5,
                padding: 10,
                fontSize: 18,
                shadowBlur: 3,
                shadowColor: '#888',
                shadowOffsetX: 0,
                shadowOffsetY: 3,
                textBorderColor: '#000',
                textBorderWidth: 3,
                color: '#fff'
            }
        }
    ],
    xAxis: {
        max: 2
    },
    yAxis: {
        max: 2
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
