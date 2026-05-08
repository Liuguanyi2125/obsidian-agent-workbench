/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=geo3d-with-different-height&gl=1
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: not-checked
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: Geo3D with Different Height
category: geo3D
titleCN: Geo3D with Different Height
*/
$.getJSON(ROOT_PATH + '/data-gl/asset/data/world-population.json', function (populationData) {
    var max = -Infinity;
    var min = Infinity;
    populationData.forEach(function (item) {
        max = Math.max(Math.log(item.value), max);
        min = Math.min(Math.log(item.value), min);
    });
    var regions = populationData.map(function (item) {
        return {
            name: item.name,
            height: ((Math.log(item.value) - min) / (max - min)) * 3
        };
    });
    myChart.setOption((option = {
        backgroundColor: '#cdcfd5',
        geo3D: {
            map: 'world',
            shading: 'lambert',
            lambertMaterial: {
                detailTexture: ROOT_PATH + '/data-gl/asset/woods.jpg',
                textureTiling: 20
            },
            postEffect: {
                enable: true,
                SSAO: {
                    enable: true,
                    radius: 3,
                    quality: 'high'
                }
            },
            groundPlane: {
                show: true
            },
            light: {
                main: {
                    intensity: 1,
                    shadow: true,
                    shadowQuality: 'high',
                    alpha: 30
                },
                ambient: {
                    intensity: 0
                },
                ambientCubemap: {
                    texture: ROOT_PATH + '/data-gl/asset/canyon.hdr',
                    exposure: 2,
                    diffuseIntensity: 0.3
                }
            },
            viewControl: {
                distance: 50
            },
            regionHeight: 0.5,
            regions: regions
        }
    }));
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
