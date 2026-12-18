import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rewear_unexpected/recommendation_model.dart';
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('real bundled trained CART model loads and predicts a catalogue match', () async {
    final model = await RecommendationModel.load();
    expect(model.predictExact(
      requestedOccasion: 'beach', requestedStyle: 'casual',
      ideaOccasion: 'beach', ideaStyle: 'casual',
    ), 2);
    expect(model.predict(
      requestedOccasion: 'any', requestedStyle: 'any',
      ideaOccasion: 'beach', ideaStyle: 'casual',
    ), 2);
  });

  test('mismatched export feature contract is rejected', () async {
    final raw = await rootBundle.loadString('assets/ml/decision_tree.json');
    final doc = Map<String, dynamic>.from(jsonDecode(raw) as Map);
    doc['features'] = <String>['wrong'];
    expect(() => RecommendationModel.fromJson(doc), throwsFormatException);
  });

  test('cyclic decision trees are rejected before inference', () async {
    final raw = await rootBundle.loadString('assets/ml/decision_tree.json');
    final doc = Map<String, dynamic>.from(jsonDecode(raw) as Map);
    final nodes = (doc['nodes'] as List)
        .map((n) => Map<String, dynamic>.from(n as Map)).toList();
    nodes[0]['left'] = 0;
    doc['nodes'] = nodes;
    expect(() => RecommendationModel.fromJson(doc), throwsFormatException);
  });

  test('unreachable nodes are rejected before inference', () async {
    final raw = await rootBundle.loadString('assets/ml/decision_tree.json');
    final doc = Map<String, dynamic>.from(jsonDecode(raw) as Map);
    final nodes = (doc['nodes'] as List)
        .map((n) => Map<String, dynamic>.from(n as Map)).toList();
    // Root is valid but no longer reaches most of the export.
    doc['root'] = 3;
    doc['nodes'] = nodes;
    expect(() => RecommendationModel.fromJson(doc), throwsFormatException);
  });

  test('related occasion and style yield partial/high classes', () async {
    final model = await RecommendationModel.load();
    expect(model.predictExact(
      requestedOccasion: 'summer', requestedStyle: 'boho',
      ideaOccasion: 'beach', ideaStyle: 'boho',
    ), 2);
    expect(model.predictExact(
      requestedOccasion: 'winter', requestedStyle: 'sporty',
      ideaOccasion: 'beach', ideaStyle: 'boho',
    ), 0);
  });

  test('all three relevance classes are reachable', () async {
    final model = await RecommendationModel.load();
    final observed = <int>{};
    for (final occasion in RecommendationModel.occasions) {
      for (final style in RecommendationModel.styles) {
        observed.add(model.predictExact(
          requestedOccasion: occasion, requestedStyle: style,
          ideaOccasion: 'beach', ideaStyle: 'boho',
        ));
      }
    }
    expect(observed, containsAll(<int>[0, 1, 2]));
  });
}
