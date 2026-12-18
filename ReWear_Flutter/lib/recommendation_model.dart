import 'dart:convert';

import 'package:flutter/services.dart';

/// Portable inference for the *trained* scikit-learn CART exported in HW3 Stage 3.
/// Synthetic labels express a designed relevance policy, not measured user taste.
class RecommendationModel {
  static const features = [
    'occasion_exact', 'style_exact', 'occasion_related', 'style_related',
  ];
  static const occasions = [
    'everyday', 'outing', 'party', 'festival', 'beach', 'summer', 'winter', 'travel', 'home',
  ];
  static const styles = [
    'boho', 'artsy', 'retro', 'cute', 'minimal', 'cozy', 'casual', 'streetwear',
    'elegant', 'quirky', 'relaxed', 'sporty', 'romantic', 'vintage', 'avant-garde',
  ];

  // Identical to generate_synthetic_data.py, Stage 2.
  static const occasionFamilies = [
    ['everyday', 'outing', 'travel'],
    ['party', 'festival', 'outing'],
    ['beach', 'summer', 'travel'],
    ['winter', 'home', 'everyday'],
  ];
  static const styleFamilies = [
    ['boho', 'artsy', 'vintage', 'retro'],
    ['casual', 'relaxed', 'sporty', 'streetwear'],
    ['cute', 'romantic', 'elegant'],
    ['minimal', 'elegant', 'casual'],
    ['quirky', 'artsy', 'avant-garde'],
    ['cozy', 'relaxed', 'casual'],
  ];

  final List<Map<String, dynamic>> _nodes;
  final int _root;
  RecommendationModel._(this._nodes, this._root);

  static Future<RecommendationModel> load() async {
    final raw = await rootBundle.loadString('assets/ml/decision_tree.json');
    return RecommendationModel.fromJson(jsonDecode(raw));
  }

  factory RecommendationModel.fromJson(dynamic payload) {
    if (payload is! Map<String, dynamic> || payload['format'] != 'rewear_cart_v1') {
      throw const FormatException('Unsupported recommendation model format');
    }
    final featureNames = payload['features'];
    if (featureNames is! List ||
        featureNames.length != features.length ||
        !List.generate(features.length, (i) => featureNames[i] == features[i]).every((ok) => ok)) {
      throw const FormatException('Model feature contract mismatch');
    }
    final rawNodes = payload['nodes'];
    if (rawNodes is! List || rawNodes.isEmpty) {
      throw const FormatException('Missing decision tree nodes');
    }
    final nodes = rawNodes.map((n) => Map<String, dynamic>.from(n as Map)).toList();
    for (var i = 0; i < nodes.length; i++) {
      final node = nodes[i];
      if (node['id'] != i || node['leaf'] is! bool) {
        throw const FormatException('Invalid decision tree node ordering');
      }
      if (node['leaf'] == true) {
        if (node['prediction'] is! int || ![0, 1, 2].contains(node['prediction'])) {
          throw const FormatException('Invalid leaf prediction');
        }
      } else {
        if (!features.contains(node['feature']) || node['threshold'] is! num || !(node['threshold'] as num).isFinite ||
            node['left'] is! int || node['right'] is! int ||
            (node['left'] as int) < 0 || (node['left'] as int) >= nodes.length ||
            (node['right'] as int) < 0 || (node['right'] as int) >= nodes.length) {
          throw const FormatException('Invalid tree branching');
        }
      }
    }
    final root = payload['root'];
    if (root is! int || root < 0 || root >= nodes.length) {
      throw const FormatException('Invalid tree root');
    }
    // Reject malformed graphs before loading them into the UI: all nodes
    // must be reachable and each path must end in a leaf, without cycles.
    final visiting = <int>{};
    final visited = <int>{};
    void visit(int id) {
      if (visiting.contains(id)) {
        throw const FormatException('Decision tree contains a cycle');
      }
      if (visited.contains(id)) return;
      visiting.add(id);
      final node = nodes[id];
      if (node['leaf'] == false) {
        visit(node['left'] as int);
        visit(node['right'] as int);
      }
      visiting.remove(id);
      visited.add(id);
    }
    visit(root);
    if (visited.length != nodes.length) {
      throw const FormatException('Decision tree contains unreachable nodes');
    }
    return RecommendationModel._(nodes, root);
  }

  static bool _related(String a, String b, List<List<String>> families) =>
      a != b && families.any((family) => family.contains(a) && family.contains(b));

  int predictExact({required String requestedOccasion, required String requestedStyle,
    required String ideaOccasion, required String ideaStyle}) {
    if (!occasions.contains(requestedOccasion) || !styles.contains(requestedStyle)) {
      throw ArgumentError('Decision Tree requires explicit supported occasion and style');
    }
    final values = <String, int>{
      'occasion_exact': requestedOccasion == ideaOccasion ? 1 : 0,
      'style_exact': requestedStyle == ideaStyle ? 1 : 0,
      'occasion_related': _related(requestedOccasion, ideaOccasion, occasionFamilies) ? 1 : 0,
      'style_related': _related(requestedStyle, ideaStyle, styleFamilies) ? 1 : 0,
    };
    var nodeId = _root;
    for (var step = 0; step < _nodes.length; step++) {
      final node = _nodes[nodeId];
      if (node['leaf'] == true) return node['prediction'] as int;
      final value = values[node['feature']]!;
      nodeId = value <= (node['threshold'] as num) ? node['left'] as int : node['right'] as int;
    }
    throw const FormatException('Cycle detected in exported decision tree');
  }

  /// `any` was not part of training. We evaluate each supported concrete value
  /// and keep the BEST possible class for each idea. This is aggregation across
  /// explicit model predictions, not an additional trained feature.
  int predict({required String requestedOccasion, required String requestedStyle,
    required String ideaOccasion, required String ideaStyle}) {
    final candidateOccasions = requestedOccasion == 'any' ? occasions : [requestedOccasion];
    final candidateStyles = requestedStyle == 'any' ? styles : [requestedStyle];
    var best = 0;
    for (final o in candidateOccasions) {
      for (final s in candidateStyles) {
        final score = predictExact(
          requestedOccasion: o, requestedStyle: s,
          ideaOccasion: ideaOccasion, ideaStyle: ideaStyle,
        );
        if (score > best) best = score;
        if (best == 2) return best;
      }
    }
    return best;
  }
}
