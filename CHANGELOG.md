# Changelog

## 1.0.0, 2027-01-01

- Camera as sensor, lens and position: pixels per metre, the classes of EN 62676-4, blind area under the camera.
- Floor plan from a YAML file, coverage in three dimensions with walls, shelves and private places.
- Search for the best places, checked against all pairs for two cameras. Cameras that see any part of a person in a private place are left out.
- Disk, network and pieces of film around alarms, tested with twelve alarms from the laboratory.
- Small versions of three camera functions: movement in a zone, a line, a zone.
- Privacy masks for plans and photos, plan as SVG, ray tracer for the picture of a camera and for the films.
