"""Build pipe geometry and convert it to an interactive 3D PDF."""

import os
import math
import shlex
import subprocess
import tempfile


CONVERTER_ENVIRONMENT_VARIABLE = "PIPECAD_PDF3D_CONVERTER"


class PipeExtract3DExportError(RuntimeError):
    """Raised when pipe geometry or its 3D PDF cannot be produced."""


def _valid(element):
    return element is not None and bool(getattr(element, "IsValid", True))


def _name(element):
    return str(getattr(element, "Name", "") or "")


def _branches(pipe):
    if not _valid(pipe):
        raise PipeExtract3DExportError("The pipe is not valid")
    if str(getattr(pipe, "Type", "")).upper() == "BRAN":
        return [pipe]
    members = list(getattr(pipe, "Members", ()) or ())
    branches = [
        member
        for member in members
        if str(getattr(member, "Type", "")).upper() == "BRAN"
    ]
    if not branches:
        raise PipeExtract3DExportError(
            "The pipe '%s' has no branches" % _name(pipe)
        )
    return branches


def _point(component, index, world):
    try:
        return component.GetPosition("Pposition", int(index), world)
    except (AttributeError, IndexError, RuntimeError, TypeError, ValueError) as ex:
        raise PipeExtract3DExportError(
            "Cannot read point %s from '%s': %s"
            % (index, _name(component), ex)
        )


def _bore(component, index, branch, arrival):
    bores = getattr(component, "Pbores", None)
    if bores is not None:
        try:
            value = float(bores[int(index)])
            if math.isfinite(value) and value > 0:
                return value
        except (IndexError, KeyError, TypeError, ValueError):
            pass
    component_attributes = ("Abore", "Lbore", "Bore")
    if not arrival:
        component_attributes = ("Lbore", "Abore", "Bore")
    for attribute in component_attributes:
        value = getattr(component, attribute, None)
        try:
            value = float(value)
            if math.isfinite(value) and value > 0:
                return value
        except (TypeError, ValueError):
            pass
    value = getattr(branch, "Hbore" if arrival else "Tbore", None)
    try:
        value = float(value)
        if math.isfinite(value) and value > 0:
            return value
    except (TypeError, ValueError):
        pass
    raise PipeExtract3DExportError(
        "Cannot determine the bore of '%s' at point %s"
        % (_name(component), index)
    )


def pipe_segments(pipe, world):
    """Return (start, end, start radius, end radius, label) pipe segments."""
    result = []
    for branch in _branches(pipe):
        for component in list(getattr(branch, "Members", ()) or ()):
            try:
                arrive = int(component.Arrive)
                leave = int(component.Leave)
            except (AttributeError, TypeError, ValueError) as ex:
                raise PipeExtract3DExportError(
                    "Cannot determine pipe points for '%s': %s"
                    % (_name(component), ex)
                )
            start = _point(component, arrive, world)
            end = _point(component, leave, world)
            radius_start = _bore(component, arrive, branch, True) / 2.0
            radius_end = _bore(component, leave, branch, False) / 2.0
            result.append(
                (
                    start,
                    end,
                    radius_start,
                    radius_end,
                    _name(component) or "Component %d" % len(result),
                )
            )
    if not result:
        raise PipeExtract3DExportError(
            "The pipe '%s' has no exportable components" % _name(pipe)
        )
    return result


def _vector(first, second):
    return (
        float(second.X) - float(first.X),
        float(second.Y) - float(first.Y),
        float(second.Z) - float(first.Z),
    )


def _normalize(vector):
    length = sum(value * value for value in vector) ** 0.5
    if length == 0:
        raise PipeExtract3DExportError("Cannot export a zero-length pipe segment")
    return tuple(value / length for value in vector)


def _cross(first, second):
    return (
        first[1] * second[2] - first[2] * second[1],
        first[2] * second[0] - first[0] * second[2],
        first[0] * second[1] - first[1] * second[0],
    )


def _tube_vertices(start, end, start_radius, end_radius, sides):
    axis = _normalize(_vector(start, end))
    reference = (0.0, 0.0, 1.0)
    if abs(sum(axis[index] * reference[index] for index in range(3))) > 0.95:
        reference = (0.0, 1.0, 0.0)
    tangent = _normalize(_cross(axis, reference))
    binormal = _normalize(_cross(axis, tangent))
    origin = (float(start.X), float(start.Y), float(start.Z))
    target = (float(end.X), float(end.Y), float(end.Z))
    vertices = []
    for center, radius in ((origin, start_radius), (target, end_radius)):
        for index in range(sides):
            angle = 2.0 * math.pi * index / sides
            cosine = math.cos(angle)
            sine = math.sin(angle)
            vertices.append(
                (
                    center[0]
                    + radius * (cosine * tangent[0] + sine * binormal[0]),
                    center[1]
                    + radius * (cosine * tangent[1] + sine * binormal[1]),
                    center[2]
                    + radius * (cosine * tangent[2] + sine * binormal[2]),
                )
            )
    return vertices


def write_obj(pipe, world, filename, sides=16):
    """Write a tube-segment OBJ mesh for a pipe."""
    if sides < 6:
        raise ValueError("At least 6 sides are required")
    vertices = []
    faces = []
    for start, end, start_radius, end_radius, _label in pipe_segments(
        pipe, world
    ):
        first = len(vertices) + 1
        vertices.extend(
            _tube_vertices(start, end, start_radius, end_radius, sides)
        )
        for index in range(sides):
            following = (index + 1) % sides
            faces.extend(
                (
                    (first + index, first + following, first + sides + following),
                    (first + index, first + sides + following, first + sides + index),
                )
            )
        faces.append(tuple(first + index for index in reversed(range(sides))))
        faces.append(
            tuple(first + sides + index for index in range(sides))
        )

    with open(filename, "w", encoding="utf-8", newline="\n") as stream:
        stream.write("# PipeCAD pipe extract\n")
        stream.write("o %s\n" % (_name(pipe) or "Pipe"))
        for vertex in vertices:
            stream.write("v %.6f %.6f %.6f\n" % vertex)
        for face in faces:
            stream.write("f %s\n" % " ".join(str(index) for index in face))


def _converter_arguments(template, source, destination):
    if not template or not str(template).strip():
        raise PipeExtract3DExportError(
            "%s is not configured" % CONVERTER_ENVIRONMENT_VARIABLE
        )
    arguments = [
        value[1:-1]
        if len(value) > 1
        and value[0] == value[-1]
        and value[0] in "\"'"
        else value
        for value in shlex.split(str(template), posix=False)
    ]
    has_source = any("{source}" in value for value in arguments)
    has_output = any("{output}" in value for value in arguments)
    arguments = [
        value.replace("{source}", source).replace("{output}", destination)
        for value in arguments
    ]
    if not has_source:
        arguments.append(source)
    if not has_output:
        arguments.append(destination)
    return arguments


def export_pdf3d(pipe, world, filename, converter=None):
    """Export one pipe to PDF 3D through a configured OBJ-to-PDF converter."""
    filename = os.path.abspath(filename)
    output_directory = os.path.dirname(filename)
    if not os.path.isdir(output_directory):
        os.makedirs(output_directory)

    template = converter or os.environ.get(CONVERTER_ENVIRONMENT_VARIABLE)
    source_handle, source = tempfile.mkstemp(
        prefix="pipecad-", suffix=".obj", dir=output_directory
    )
    os.close(source_handle)
    output_handle, temporary_output = tempfile.mkstemp(
        prefix="pipecad-", suffix=".pdf", dir=output_directory
    )
    os.close(output_handle)
    os.remove(temporary_output)
    try:
        write_obj(pipe, world, source)
        arguments = _converter_arguments(template, source, temporary_output)
        try:
            completed = subprocess.run(
                arguments,
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except (OSError, subprocess.SubprocessError) as ex:
            raise PipeExtract3DExportError(
                "Cannot run the 3D PDF converter: %s" % ex
            )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "").strip()
            raise PipeExtract3DExportError(
                "The 3D PDF converter failed%s"
                % (": " + detail if detail else "")
            )
        if (
            not os.path.isfile(temporary_output)
            or os.path.getsize(temporary_output) == 0
        ):
            raise PipeExtract3DExportError(
                "The 3D PDF converter did not create '%s'" % filename
            )
        os.replace(temporary_output, filename)
        return filename
    finally:
        if os.path.isfile(source):
            os.remove(source)
        if os.path.isfile(temporary_output):
            os.remove(temporary_output)
