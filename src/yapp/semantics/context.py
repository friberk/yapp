from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from ..ast.nodes import Flag, Span


@dataclass
class GroupInfo:
    index: int
    name: Optional[str]
    start: int
    end: int


@dataclass
class ScopeFlags:
    set_flags: Set[Flag] = field(default_factory=set)
    unset_flags: Set[Flag] = field(default_factory=set)

    def effective(self, parent: "ScopeFlags") -> "ScopeFlags":
        # Start from parent flags, then apply overrides
        eff_set = set(parent.set_flags)
        eff_unset = set(parent.unset_flags)
        for f in self.set_flags:
            eff_set.add(f)
            if f in eff_unset:
                eff_unset.remove(f)
        for f in self.unset_flags:
            eff_unset.add(f)
            if f in eff_set:
                eff_set.remove(f)
        return ScopeFlags(eff_set, eff_unset)


@dataclass
class SemanticsContext:
    text: str
    # running capture index
    next_capture_index: int = 1
    # flat list of groups
    groups: List[GroupInfo] = field(default_factory=list)
    # name -> indices list (allow dup names under J)
    name_to_indices: Dict[str, List[int]] = field(default_factory=dict)
    # stack for branch reset base indices
    branch_reset_stack: List[int] = field(default_factory=list)
    # flag scopes
    flag_stack: List[ScopeFlags] = field(default_factory=lambda: [ScopeFlags()])

    def push_flags(self, s: ScopeFlags) -> None:
        combined = s.effective(self.flag_stack[-1])
        self.flag_stack.append(combined)

    def pop_flags(self) -> None:
        self.flag_stack.pop()

    def current_flags(self) -> ScopeFlags:
        return self.flag_stack[-1]

    def add_group(self, start: int, end: int, name: Optional[str]) -> int:
        idx = self.next_capture_index
        self.next_capture_index += 1
        self.groups.append(GroupInfo(idx, name, start, end))
        if name is not None:
            self.name_to_indices.setdefault(name, []).append(idx)
        return idx

    def enter_branch_reset(self) -> None:
        self.branch_reset_stack.append(self.next_capture_index)

    def exit_branch_reset(self) -> None:
        base = self.branch_reset_stack.pop()
        self.next_capture_index = base

    def snapshot_for_branch(self) -> int:
        # Each branch of a branch-reset group starts from same base
        if not self.branch_reset_stack:
            return self.next_capture_index
        return self.branch_reset_stack[-1]

    def start_branch(self) -> None:
        if self.branch_reset_stack:
            base = self.branch_reset_stack[-1]
            self.next_capture_index = base

    def group_defined_to_left(self, target_index: int, position: int) -> bool:
        # PCRE rule uses textual left-to-right order of group openings, not closures.
        for g in self.groups:
            if g.index == target_index and g.start <= position:
                return True
        return False


