from setuptools import setup

setup(
    name="space_taxi",
    options={
        "build_apps": {
            "gui_apps": {"space_taxi": "main.py"},
            "log_filename": "$USER_APPDATA/space_taxi/output.log",
            "log_append": False,
            "plugins": [
                "pandagl",
                "p3openal_audio",
            ],
            # Freeze the glTF loader so the frozen exe can read .glb at runtime.
            "include_modules": {"*": ["gltf"]},
            "include_patterns": [
                "**/*.glb",
                "**/*.png",
                "**/*.jpg",
                "**/*.ogg",
            ],
            # Skip the redundant source-model formats the game never loads.
            "exclude_patterns": [
                "**/*.fbx",
                "**/*.obj",
                "**/*.stl",
                "**/*.dae",
                "**/*.mtl",
                "**/*.svg",
                "**/*.url",
                "**/*.txt",
            ],
            # Convert .glb to optimized .bam during the build.
            "bam_model_extensions": [".glb", ".gltf"],
            "platforms": ["win_amd64"],
        }
    },
)
