@tool
extends EditorScenePostImport
# Post-import script for models painted with a colour attribute.
#
# Godot's glTF importer can leave "Vertex Color > Use as Albedo" off on some
# surfaces that carry painted colours (seen in 4.7.2 on the first surface of
# each mesh), and those surfaces then draw in the flat material colour. This
# turns the flag on for every surface that has vertex colours.
#
# Use: copy next to the model in the Godot project, select the .glb in the
# FileSystem dock, Import tab > Import Script > Path, Reimport.


func _post_import(scene):
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		var mesh = node.mesh
		if mesh == null:
			continue
		for s in mesh.get_surface_count():
			var mat = mesh.surface_get_material(s)
			if mat is BaseMaterial3D and mesh.surface_get_format(s) & Mesh.ARRAY_FORMAT_COLOR:
				mat.vertex_color_use_as_albedo = true
	return scene
