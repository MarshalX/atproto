import typing_extensions as te
from sphinxcontrib.autodoc_pydantic.directives.autodocumenters import PydanticFieldDocumenter


class FieldDocumenter(PydanticFieldDocumenter):
    """Shows the values of constraints as literals. As markup, the asterisk of ``image/*`` starts an emphasis."""

    @te.override
    def add_constraints(self) -> None:
        constraints = self.pydantic.inspect.fields.get_constraints(self.pydantic_field_name)
        if not constraints:
            return

        source_name = self.get_sourcename()
        self.add_line(':Constraints:', source_name)
        for name, value in constraints.items():
            self.add_line(f'   - **{name}** = ``{value}``', source_name)

        self.add_line('', source_name)
