from bdalpr.environment.system_info import (
    SystemInfo,
    get_system_info,
    system_info_as_dict,
)


def test_system_info_has_required_fields() -> None:
    info = get_system_info()
    assert isinstance(info, SystemInfo)
    assert info.operating_system
    assert info.os_release
    assert info.architecture
    assert info.logical_cpu_count is None or info.logical_cpu_count > 0
    assert info.total_memory_bytes is None or info.total_memory_bytes > 0


def test_system_info_dictionary_is_serializable_shape() -> None:
    info = system_info_as_dict()
    assert set(info) == {
        "operating_system",
        "os_release",
        "architecture",
        "processor",
        "logical_cpu_count",
        "total_memory_bytes",
    }
    assert all(value is None or isinstance(value, (str, int)) for value in info.values())
