from odoo import models


class Basel(models.AbstractModel):
    _inherit = "base"

    def modified(self, fnames, create=False, before=False):
        # This method is overridden to avoid the notification of the modified field
        if self.env.context.get("disable_recompute"):
            return
        return super().modified(fnames, create, before)

    def _enable_recompute(self, records_by_model=None):
        """
        Enables recomputation for the specified records by adding their fields to the
        computation queue. This function identifies the fields that need to be
        recomputed for "sale.order" and "sale.order.line", and then adds those fields
        to the environment's computation queue for the corresponding records.

        Parameters:
            records_by_model (dict[str:recordset]): Dict with the records to be recomputed per model.

        Returns:
            None
        """
        if not records_by_model:
            records_by_model = {self._name: self}
        for m, fields in self._get_fields_to_compute(records_by_model).items():
            records = records_by_model.get(m)
            if records:
                for f in fields:
                    self.env.add_to_compute(self.env[m]._fields[f], records=records)

    def _get_fields_to_compute(self, model_names):
        """
        Analyze and retrieve information about fields requiring computation and their dependencies within
        specific models. The method generates a mapping of models and fields that are computed and stored,
        including dependencies for these computed fields.

        Attributes
        ----------
        env : dict
            Environment containing models and their specifications.

        Parameters
        ----------
        model_names : list[str] | None
            A list of model names to analyze. If not provided, the current model (`self._name`) will
            be used as the default. Each element in the list represents a model within the environment.

        Returns
        -------
        dict[str, list[str]]
            A dictionary where keys are model names and values are lists of field names. The fields
            listed are store-computed fields for the respective models.

        """
        if not model_names:
            model_names = [self._name]

        result = {}
        models_to_analyze = {}
        dependent_fields = {}

        def get_field_depends(field):
            """Safely get dependencies of a field."""
            if hasattr(field, "_depends"):
                return field._depends or []
            return []

        def get_dependent_models(field):
            """Get models that have computed fields depending on the given field."""
            dependents = []
            for model in self.env.values():
                if not model._abstract:
                    for f in model._fields.values():
                        if f.compute:
                            deps = get_field_depends(f)
                            field_path = f"{field.model_name}.{field.name}"
                            if any(dep.startswith(field_path) for dep in deps):
                                dependents.append((model._name, f.name))
            return dependents

        # First pass: collect all models to analyze
        models_queue = list(model_names)
        while models_queue:
            model_name = models_queue.pop(0)
            if model_name in models_to_analyze:
                continue

            model = self.env[model_name]
            models_to_analyze[model_name] = model

            # Analyze fields
            for fname, field in model._fields.items():
                if field.compute and field.store:
                    # Add to result list with dependencies
                    if result.get(model_name):
                        result[model_name] += [fname]
                    else:
                        result[model_name] = [fname]

                    # Process dependent fields
                    dependent_fields_list = get_dependent_models(field)
                    if dependent_fields_list:
                        dependent_fields.setdefault(model_name, {}).setdefault(
                            fname, []
                        ).extend(dependent_fields_list)
                        models_queue.extend(
                            model_name
                            for model_name, _ in dependent_fields_list
                            if model_name not in models_to_analyze
                        )
                        # Add dependent fields to result
                        for dep_model, dep_field in dependent_fields_list:
                            if dep_model not in models_to_analyze:
                                dep_field_obj = self.env[dep_model]._fields[dep_field]
                                if dep_field_obj.compute and dep_field_obj.store:
                                    if result.get(dep_model):
                                        result[dep_model] += [dep_field]
                                    else:
                                        result[model_name] = [dep_field]
        return result
