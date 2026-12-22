#!/bin/bash
# surfaces and furniture (CC0, polyhaven.com)
set -euo pipefail
P="python3 src/videos/under-the-bed-three/cloud/polyhaven.py"
$P models 2k cardboard_box_01 ClassicNightstand_01 alarm_clock_01
$P models 1k sofa_02 modern_coffee_table_01 modern_wooden_cabinet potted_plant_04 hanging_picture_frame_01 rubber_boots vintage_suitcase trashbag wicker_basket_01 book_encyclopedia_set_01
$P textures 2k laminate_floor_02 laminate_floor_03 painted_plaster_wall long_white_tiles square_tiles_03 rough_linen denim_fabric_03 waffle_pique_cotton dirty_carpet asphalt_02 leafy_grass red_brick_03
