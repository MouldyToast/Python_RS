from central_common.runtime import central_object


class OpenRuneSql:
    @staticmethod
    def text(path: str, *replacements: tuple[str, str]) -> str:
        sql = str(central_object("dev.or2.sql.OpenRuneSql").text(path))
        for marker, value in replacements:
            sql = sql.replace(marker, value)
        return sql
