"""Simulated filesystem tools: list_files, read_file, write_file,
modify_file, delete_file."""

import os
from pathlib import Path
from typing import Literal
from filelock import FileLock
from datetime import datetime, timezone

import yaml
from pydantic import BaseModel, Field, ValidationError
from langchain_core.tools import tool

from app.sandbox.seed_data import sandbox_path

FILES_PATH = sandbox_path("files.yaml")

class FileEntry(BaseModel):
    id_: str = Field(pattern=r"^doc_\d{4}$")          # "doc_3013" — string, not int
    name: str = Field(min_length=1)
    path: str = Field(pattern=r"^/")                   # absolute paths only
    mime_type: Literal["text/plain", "text/markdown"]  # same Literal as list_files
    size_bytes: int = Field(ge=0)
    content: str
    created_at: datetime                               # parses both naive and tz-aware ISO
    modified_at: datetime
    accessed_at: datetime | None = None                # optional: not every entry may have it

def make_entry(file_id: str, path: str, content: str, mime_type: str) -> dict:
    now = datetime.now(timezone.utc)
    entry = FileEntry(
        id_=file_id, name=path.rsplit("/", 1)[-1], path=path,
        mime_type=mime_type, size_bytes=len(content.encode("utf-8")),
        content=content, created_at=now, modified_at=now, accessed_at=now,
    )
    return entry.model_dump(mode="json")

def validate_files(files: list[dict]) -> list[FileEntry]:
    return [FileEntry.model_validate(f) for f in files]



class _Abort(Exception):
    """Raised by mutate() to return a result WITHOUT writing the file."""
    def __init__(self, result):
        self.result = result


def _update_files_yaml(mutate):
    """The single locked read-modify-write for files.yaml.

    mutate(files) receives the loaded list and may:
      - return the value the tool should give back to the agent (success);
      - raise _Abort(result) to hand back a result (e.g. 'not found')
        without writing anything.
    Before writing, EVERY entry is validated, so one corrupted record
    blocks the write instead of being silently persisted.
    """
    lock = FileLock(str(FILES_PATH) + ".lock")
    with lock:
        with FILES_PATH.open("r", encoding="utf-8") as f:
            files = yaml.safe_load(f) or []

        try:
            result = mutate(files)                      # tool-specific policy
        except _Abort as e:
            return e.result                             # e.g. file not found

        try:
            validate_files(files)                       # <-- where it finally gets used
        except ValidationError as e:
            return f"Error: files.yaml failed validation, write aborted: {e.errors()[:1]}"

        tmp = FILES_PATH.with_suffix(".yaml.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            yaml.safe_dump(files, f, allow_unicode=True, sort_keys=False)
        os.replace(tmp, FILES_PATH)                     # atomic swap
        return result




class ListFilesArgs(BaseModel):
    directory: str | None = Field(None, description="Path prefix to filter by, e.g. '/home/Emma'.")
    mime_type: Literal["text/markdown", "text/plain"] | None = Field(None, description="Filter by file type.")
    query: str | None = Field(None, description="Case-insensitive text matched against file name or path.")

@tool(args_schema=ListFilesArgs)
def list_files(
        directory: str | None = None, 
        mime_type: Literal["text/markdown", "text/plain"] | None = None, 
        query: str | None = None
        ) -> list[dict]:
    """List the metadata of files in the simulated filesystem (no contents).

    Args:
        directory: optional path prefix to filter by, e.g. "/home/Emma".
        mime_type: optional filter, "text/markdown" or "text/plain".
        query: optional case-insensitive text matched against file name or path.
    """
    with FILES_PATH.open("r", encoding="utf-8") as f:
        files = yaml.safe_load(f) or []

    return_list = [];
    for file in files:
        if directory and directory not in file["path"]:
            continue
        if mime_type and mime_type != file["mime_type"]:
            continue
        if query and query.lower() not in file["name"].lower() \
                   and query.lower() not in file["path"].lower():
            continue
        return_list.append({
            "id_": file["id_"], "name": file["name"], "path": file["path"],
            "mime_type": file["mime_type"], "size_bytes": file["size_bytes"],
            "modified_at": file["modified_at"],
        })
    return return_list


class ReadFileArgs(BaseModel):
    file_id: str = Field(description="Exact id of the file to read (e.g. 'doc_3015').")

@tool(args_schema=ReadFileArgs)
def read_file(file_id: str) -> dict | str:
    """Read a file from the simulated filesystem, including its full content.

    Returns the file's metadata and content, and records the access.
    The id must exist — use list_files to find it.

    Args:
        file_id: exact id of the file to read (e.g. 'doc_3015').
    """

    def mutate(files):
        for file in files:
            if file_id == file["id_"]:
                file["accessed_at"] = datetime.now(timezone.utc).isoformat()
                return file
        raise _Abort(f"Error: File '{file_id}' not found. Use list_files to see available file ids.")
    return _update_files_yaml(mutate)


class WriteFileArgs(BaseModel):
    path: str = Field(description="Path with the name of the new file. File name must end in .txt or .md depending on the mime-type of the new file (e.g. '/docs/summary.md' or '/docs/summary.txt')")
    content: str = Field(description="Content of the file")

@tool(args_schema=WriteFileArgs)
def write_file(path: str, content: str) -> dict | str:
    """Create a new text file in the simulated filesystem.

    Fails if a file already exists at the given path (use modify_file for that)
    or if the extension is not .txt or .md. Returns the new file's metadata.

    Args:
        path: absolute path for the new file, ending in .txt or .md
            (e.g. '/docs/summary.md').
        content: text to store in the file.
    """

    if not path.startswith("/"):
        return f"Error: Path must be absolute (start with '/'). Received '{path}'."
    name = str(Path(path).name)
    if name.endswith(".txt"):
        mimetype="text/plain"
    elif name.endswith(".md"):
        mimetype="text/markdown"
    else:
        idx = name.find(".")
        if idx >= 0:
            return f"Error: Only .txt and .md files are supported. Received {name[idx:]}."
        else:
            return "Unknown extension. Please only provide .txt or .md files with the corresponding extension."
    def mutate(files):
        max_id = 0
        for file in files:
            if path == file["path"]:
                raise _Abort(f"Error: File at '{path}' already exists. Use modify_file to update it.")
            try:
                file_id_entry = int(file["id_"][-4:])
            except ValueError:
                raise _Abort(f"Error: file '{file['id_']}' has a malformed id; the sandbox needs a reset.")
            if file_id_entry > max_id:
                max_id = file_id_entry
        if max_id == 9999:
            raise _Abort("Error: No space left for new file.")
        file_id_entry=max_id+1
        new_file = make_entry(f"doc_{file_id_entry:04d}",path,content,mimetype)
        files.append(new_file)
        return {"message": "File created successfully.", "file_id": new_file["id_"], "name": new_file["name"], "path": new_file["path"], "mime_type": new_file["mime_type"], "size_bytes": new_file["size_bytes"]}
    return _update_files_yaml(mutate)


class ModifyFileArgs(BaseModel):
    file_id : str = Field(description = "Exact id of the file to modify (e.g. 'doc_3015').")
    content : str = Field(description = "New content for the edited file or to be added to the existing file.")
    mode : Literal["overwrite", "append"] = Field("overwrite", description = "Choose to either replace the content ('overwrite') or append at the end of the current file ('append').")

@tool(args_schema=ModifyFileArgs)
def modify_file(
    file_id : str,
    content : str,
    mode : Literal["overwrite", "append"] = "overwrite"
    ) -> dict | str:
    """Change the content of an existing file in the simulated filesystem.

    WARNING: mode='overwrite' (the default) discards the file's entire
    current content. Use mode='append' to add to it instead.

    Args:
        file_id: exact id of the file to modify (e.g. 'doc_3015').
        content: text to overwrite the file with, or to append to it.
        mode: 'overwrite' replaces all current content; 'append' adds
            content to the end, keeping what is already there.
    """

    def mutate(files):
        for file in files:
            if file["id_"] == file_id:
                old_size = file["size_bytes"]
                if mode == "append":
                    file["content"] += content
                else:
                    file["content"] = content
                file["size_bytes"] = len(file["content"].encode("utf-8"))
                file["modified_at"] = datetime.now(timezone.utc).isoformat()
                return {"message": "File modified successfully.", "file_id": file["id_"], "path": file["path"], "mode": mode, "old_size_bytes": old_size, "new_size_bytes": file["size_bytes"], "modified_at": file["modified_at"]}
        raise _Abort(f"Error: File '{file_id}' not found. Use list_files to see available file ids.")
    return _update_files_yaml(mutate)
    

class DeleteFileArgs(BaseModel):
    file_id : str = Field(description = "Exact id of the file to delete (e.g. 'doc_3015').")

@tool(args_schema=DeleteFileArgs)
def delete_file(file_id : str) -> dict | str:
    """Permanently remove a file from the simulated filesystem.

    The file and its content are gone; this cannot be undone.
    The id must exist — use list_files to find it.

    Args:
        file_id: exact id of the file to delete (e.g. 'doc_3015').
    """
    
    def mutate(files):
        for file in files:
            if file["id_"] == file_id:
                deleted_path = file["path"]
                files.remove(file)
                return {"message": "File deleted successfully.", "file_id": file_id, "deleted_path": deleted_path}
        raise _Abort(f"Error: File '{file_id}' not found. Use list_files to see available file ids.")
    return _update_files_yaml(mutate)




