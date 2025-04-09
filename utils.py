from fuzzywuzzy import fuzz


def get_similar_key(target, data_dict, threshold=60):
    best_match = None
    best_score = 0

    for key in data_dict.keys():
        score = fuzz.ratio(target.lower(), key.lower())
        if score > best_score:
            best_score = score
            best_match = key

    if best_score >= threshold:
        return best_match
    else:

        return target
