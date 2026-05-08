/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=geo3d&gl=1
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: not-checked
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: Geo3D
category: geo3D
titleCN: Geo3D
*/
option = {
    geo3D: {
        map: 'world',
        lambertMaterial: {
            baseTexture: ROOT_PATH + '/data-gl/asset/woods.jpg',
            textureTiling: 10
        },
        postEffect: {
            enable: true,
            SSAO: {
                enable: true,
                radius: 1
            }
        },
        groundPlane: {
            show: true
        },
        light: {
            main: {
                intensity: 1,
                shadow: true
            },
            ambientCubemap: {
                texture: ROOT_PATH + '/data-gl/asset/canyon.hdr'
            }
        },
        viewControl: {
            distance: 50
        },
        itemStyle: {
            borderColor: '#000',
            borderWidth: 0.5
        },
        boxHeight: 1.0
    }
};
myChart.on('click', function () {
    alert('click');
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
