import itertools
import sys

def verify_seating_arrangement(submitted_solutions):
    """
    Programmatic verifier for the seating arrangement problem.
    """
    people = ["Henry", "Frank", "Carol", "Dave", "Eve", "Bob", "Alice", "Grace"]
    
    # Define constraint checking logic
    def is_valid(arr):
        # Constraint 1: No two of Dave, Grace, Alice, Carol may sit in consecutive positions.
        g1 = {"Dave", "Grace", "Alice", "Carol"}
        # Constraint 2: No two of Carol, Dave, Frank, Henry may sit in consecutive positions.
        g2 = {"Carol", "Dave", "Frank", "Henry"}
        # Constraint 3: No two of Carol, Eve, Grace may sit in consecutive positions.
        g3 = {"Carol", "Eve", "Grace"}
        
        for i in range(len(arr) - 1):
            p1, p2 = arr[i], arr[i+1]
            if p1 in g1 and p2 in g1:
                return False
            if p1 in g2 and p2 in g2:
                return False
            if p1 in g3 and p2 in g3:
                return False
                
        # Constraint 4: Alice must sit before Bob
        if arr.index("Alice") > arr.index("Bob"):
            return False
        return True

    # 1. Generate canonical ground truth
    ground_truth = set(perm for perm in itertools.permutations(people) if is_valid(perm))
    
    # 2. Check submitted solution set
    errors = []
    
    # Ensure no duplicates in submission
    submitted_tuples = []
    for sol in submitted_solutions:
        if isinstance(sol, str):
            # Parse comma-separated string
            parsed = tuple(name.strip() for name in sol.split(","))
        else:
            parsed = tuple(sol)
        submitted_tuples.append(parsed)
        
    submitted_set = set(submitted_tuples)
    
    if len(submitted_tuples) != len(submitted_set):
        errors.append("Duplicate arrangements detected in the submission.")
        
    # Check if any submitted arrangement is invalid
    for idx, arr in enumerate(submitted_tuples):
        if len(arr) != 8:
            errors.append(f"Arrangement {idx+1} does not contain exactly 8 people: {arr}")
            continue
        missing_people = set(people) - set(arr)
        if missing_people:
            errors.append(f"Arrangement {idx+1} is missing people: {missing_people}")
            continue
        if not is_valid(arr):
            errors.append(f"Arrangement {idx+1} violates the constraints: {arr}")

    # Check completeness
    missing_solutions = ground_truth - submitted_set
    extra_solutions = submitted_set - ground_truth
    
    if missing_solutions:
        errors.append(f"Submission is incomplete. Missing solutions: {missing_solutions}")
    if extra_solutions:
        errors.append(f"Submission contains invalid arrangements: {extra_solutions}")
        
    if errors:
        print("VERIFICATION FAILED:")
        for err in errors:
            print(f"- {err}")
        return False
        
    print(f"VERIFICATION SUCCESSFUL! Exactly {len(ground_truth)} arrangements match the canonical solution set.")
    return True

# Example execution of the verifier
if __name__ == "__main__":
    test_solutions = [
        "Henry, Grace, Frank, Alice, Eve, Dave, Bob, Carol",
        "Frank, Grace, Henry, Alice, Eve, Dave, Bob, Carol",
        "Dave, Eve, Henry, Alice, Frank, Grace, Bob, Carol",
        "Dave, Eve, Henry, Grace, Frank, Alice, Bob, Carol",
        "Dave, Eve, Frank, Alice, Henry, Grace, Bob, Carol",
        "Dave, Eve, Frank, Grace, Henry, Alice, Bob, Carol",
        "Dave, Eve, Alice, Henry, Grace, Frank, Bob, Carol",
        "Dave, Eve, Alice, Frank, Grace, Henry, Bob, Carol",
        "Alice, Henry, Grace, Frank, Eve, Dave, Bob, Carol",
        "Alice, Frank, Grace, Henry, Eve, Dave, Bob, Carol",
        "Grace, Henry, Alice, Frank, Eve, Dave, Bob, Carol",
        "Grace, Frank, Alice, Henry, Eve, Dave, Bob, Carol"
    ]
    
    verify_seating_arrangement(test_solutions)
