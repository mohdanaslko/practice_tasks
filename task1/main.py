project_name = input("Enter the project name: ")
description = input("Enter the project description: ")
installation_steps = input("Enter the installation steps: ")
usage = input("Enter the usage instructions: ")

readme_content = f"# {project_name}\n\n## Description\n{description}\n\n## Installation\n{installation_steps}\n\n## Usage\n{usage}"

with open("README.md", "w") as readme_file:
    readme_file.write(readme_content)