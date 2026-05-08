/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=globe-layers&gl=1
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: not-checked
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: Globe Layers
category: globe
titleCN: 地球图层
difficulty: 1
videoStart: 2000
videoEnd: 6000
*/
option = {
    backgroundColor: '#000',
    globe: {
        baseTexture: ROOT_PATH + '/data-gl/asset/earth.jpg',
        heightTexture: ROOT_PATH + '/data-gl/asset/bathymetry_bw_composite_4k.jpg',
        displacementScale: 0.1,
        shading: 'lambert',
        environment: ROOT_PATH + '/data-gl/asset/starfield.jpg',
        light: {
            ambient: {
                intensity: 0.1
            },
            main: {
                intensity: 1.5
            }
        },
        layers: [
            {
                type: 'blend',
                blendTo: 'emission',
                texture: ROOT_PATH + '/data-gl/asset/night.jpg'
            },
            {
                type: 'overlay',
                texture: ROOT_PATH + '/data-gl/asset/clouds.png',
                shading: 'lambert',
                distance: 5
            }
        ]
    },
    series: []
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
